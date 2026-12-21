import java.io.*;
import java.nio.file.*;
import java.util.*;
import org.apache.spark.*;
import org.apache.spark.api.java.*;
import org.apache.spark.scheduler.*;
import org.apache.spark.executor.TaskMetrics;
import org.apache.spark.broadcast.Broadcast;
import scala.Tuple2;

/** Collect stage aggregates only. No user names, hosts, or raw Spark event logs are exported. */
public class Profile {
    static final int PARTS = 8, ROUNDS = 3;
    static final boolean TRANSFER="1".equals(System.getenv("BD16_TRANSFER"));
    static final String[] JOBS = TRANSFER ? new String[]{"InHistogram","HubMax","CrossBlock"} : new String[]{"TokenCount", "RangeSort", "PageRank", "KMeans"};
    static final class Metric {
        long start, end, run, cpu, gc, read, written, peak, spill;
        int tasks;
    }
    static final class Tracker extends SparkListener {
        TreeMap<Integer, Metric> rows = new TreeMap<>();
        public void onStageSubmitted(SparkListenerStageSubmitted e) {
            Metric m = new Metric();
            m.start = (Long)e.stageInfo().submissionTime().get();
            rows.put(e.stageInfo().stageId(),m);
        }
        public void onTaskEnd(SparkListenerTaskEnd e) {
            Metric m = rows.get(e.stageId());
            TaskMetrics v = e.taskMetrics();
            if(v==null) throw new IllegalStateException("No task metrics");
            m.tasks++;
            m.run+=v.executorRunTime();
            m.cpu+=v.executorCpuTime();
            m.gc+=v.jvmGCTime();
            m.read+=v.shuffleReadMetrics().totalBytesRead();
            m.written+=v.shuffleWriteMetrics().bytesWritten();
            m.peak=Math.max(m.peak,v.peakExecutionMemory());
            m.spill+=v.diskBytesSpilled();
        }
        public void onStageCompleted(SparkListenerStageCompleted e) {
            rows.get(e.stageInfo().stageId()).end = (Long)e.stageInfo().completionTime().get();
        }
        void flush(JavaSparkContext sc, PrintWriter out, String key, double ms, double check) throws Exception {
            sc.sc().listenerBus().waitUntilEmpty(60000);
            int index=0;
            long prev=-1;
            for (var r:rows.entrySet()) {
                var m=r.getValue();
                if(m.tasks!=PARTS || m.end<m.start || m.start<prev)
                    throw new IllegalStateException("Unexpected stage topology or retry: "+r.getKey());
                prev=m.end;
                out.printf(Locale.ROOT,"%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%.3f,%.9f%n",
                    key,index++,r.getKey(),m.end-m.start,m.tasks,m.run,m.cpu,m.gc,
                    m.read,m.written,m.peak,m.spill,ms,check);
            }
            if(index==0) throw new IllegalStateException("No stages");
            rows.clear();
            out.flush();
        }
    }
    static final class Range extends Partitioner {
        public int numPartitions() {return PARTS;}
        public int getPartition(Object key) {return (int)(((Long)key >>> 32)*PARTS/1000000L);}
    }
    static final class Input {
        List<Long> edges=new ArrayList<>();
        List<double[]> features=new ArrayList<>();
        int[] out=new int[1000000], in=new int[1000000], nodes;
        Input(int stride) throws IOException {
            try(var f=Files.newBufferedReader(Paths.get("data/"+stride+".tsv"))){
                for(String line;(line=f.readLine())!=null;){
                    int tab=line.indexOf('\t');
                    int a=Integer.parseInt(line.substring(0,tab)), b=Integer.parseInt(line.substring(tab+1));
                    edges.add(((long)a<<32)|b);
                    out[a]++;
                    in[b]++;
                }
            }
            int[] vs = new int[out.length];
            int n=0;
            for(int i=0;i<out.length;i++) if(out[i]+in[i]>0){
                vs[n++]=i;
                features.add(new double[]{Math.log1p(out[i]),Math.log1p(in[i])});
            }
            nodes=Arrays.copyOf(vs,n);
        }
    }
    static double run(JavaSparkContext sc, Input d, String job) {
        JavaRDD<Long> edges=sc.parallelize(d.edges,PARTS);
        if(job.equals("InHistogram")){
            // Count vertices of each positive in-degree using two shuffles.
            Map<Long,Long> hist=edges.mapToPair(e->new Tuple2<>(e.intValue(),1L))
                    .reduceByKey(Long::sum,PARTS).values().mapToPair(v->new Tuple2<>(v,1L))
                    .reduceByKey(Long::sum,PARTS).collectAsMap();
            long mass=0;
            for(var p:hist.entrySet()) mass+=p.getKey()*p.getValue();
            if(mass!=d.edges.size()) throw new AssertionError("Histogram");
            return hist.size();
        }
        if(job.equals("HubMax")){
            long result=edges.mapToPair(e->new Tuple2<>((int)(e>>>32),1L))
                .reduceByKey(Long::sum,PARTS).values().reduce(Math::max);
            int check=0;
            for(int v:d.nodes) check=Math.max(check,d.out[v]);
            if(result!=check) throw new AssertionError("Hub degree");
            return result;
        }
        if(job.equals("CrossBlock")){
            // A map-only cut count for eight contiguous vertex ID ranges.
            long cut=edges.filter(e->(e>>>32)/125000!=e.intValue()/125000).count();
            long check=0;
            for(long e:d.edges) if((e>>>32)/125000!=(int)e/125000) check++;
            if(cut!=check) throw new AssertionError("Block cut");
            return cut;
        }
        if(job.equals("TokenCount")){
            long sum=edges.flatMapToPair(x->Arrays.asList(new Tuple2<>((int)(x>>>32),1L),
                         new Tuple2<>(x.intValue(),1L)).iterator())
                    .reduceByKey(Long::sum,PARTS).values().reduce(Long::sum);
            if(sum!=2L*d.edges.size()) throw new AssertionError("Token count");
            return sum;
        }
        if(job.equals("RangeSort")){
            List<long[]> stats=edges.mapToPair(x->new Tuple2<>(x,1))
                .repartitionAndSortWithinPartitions(new Range())
                .keys().mapPartitions(it->{
                    long n=0, first=-1, last=-1;
                    while(it.hasNext()){
                        long k=it.next();
                        if(n++==0) first=k;
                        if(k<last) throw new AssertionError("Unsorted partition");
                        last=k;
                    }
                    return Collections.singletonList(new long[]{n,first,last}).iterator();
                }).collect();
            long n=0,last=-1;
            for(long[] row:stats) if(row[0]>0){
                if(row[1]<last) throw new AssertionError("Unsorted boundaries");
                n+=row[0]; last=row[2];
            }
            if(n!=d.edges.size()) throw new AssertionError("Missing rows");
            return n;
        }
        if(job.equals("PageRank")){
            int n=d.nodes.length;
            double[] rank=new double[d.out.length];
            for(int v:d.nodes) rank[v]=1.0/n;
            double total=0;
            for(int r=0;r<ROUNDS;r++){
                double missing=0;
                double[] share=new double[rank.length];
                for(int v:d.nodes) if(d.out[v]==0) missing+=rank[v]; else share[v]=rank[v]/d.out[v];
                Broadcast<double[]> bc=sc.broadcast(share);
                var incoming=edges.mapToPair(e->new Tuple2<>(e.intValue(),bc.value()[(int)(e>>>32)]))
                    .reduceByKey(Double::sum,PARTS).collectAsMap();
                bc.destroy(true);
                total=0;
                for(int v:d.nodes){
                    rank[v]=(.15+.85*missing)/n+.85*incoming.getOrDefault(v,0.0);
                    total+=rank[v];
                }
                if(Math.abs(total-1)>1e-6) throw new AssertionError("Rank mass");
            }
            return total;
        }
        if(!job.equals("KMeans")) throw new IllegalArgumentException(job);
        JavaRDD<double[]> points=sc.parallelize(d.features,PARTS);
        double[][] centers={{0,1},{1,0},{1,1},{2,2}};
        double previous=Double.POSITIVE_INFINITY;
        for(int t=0;t<ROUNDS;t++){
            final double[][] c=centers;
            var sums=points.mapToPair(p->{
                int closest=0;
                double dist=Double.POSITIVE_INFINITY;
                for(int i=0;i<c.length;i++){
                    double x=p[0]-c[i][0], y=p[1]-c[i][1], s=x*x+y*y;
                    if(s<dist){dist=s; closest=i;}
                }
                return new Tuple2<>(closest,new double[]{p[0],p[1],1,dist});
            }).reduceByKey((a,b)->new double[]{a[0]+b[0],a[1]+b[1],a[2]+b[2],a[3]+b[3]},PARTS).collectAsMap();
            double loss=0,n=0;
            centers=c.clone();
            for(var entry:sums.entrySet()){
                double[] a=entry.getValue();
                centers[entry.getKey()]=new double[]{a[0]/a[2],a[1]/a[2]};
                n+=a[2]; loss+=a[3];
            }
            if(n!=d.nodes.length || loss>previous+1e-5) throw new AssertionError("KMeans loss");
            previous=loss;
        }
        return previous;
    }
    public static void main(String[] args) throws Exception {
        int slots=Integer.parseInt(args[0]), repeats=args.length>1?Integer.parseInt(args[1]):13;
        if(slots!=2 && slots!=4) throw new IllegalArgumentException("Specify 2 or 4");
        SparkConf conf=new SparkConf().setAppName("BD16").setIfMissing("spark.master","local["+slots+"]")
            .set("spark.ui.enabled","false").set("spark.driver.host","127.0.0.1")
            .set("spark.driver.bindAddress","127.0.0.1").set("spark.default.parallelism","8")
            .set("spark.locality.wait","0s").set("spark.shuffle.io.preferDirectBufs","false")
            .set("spark.driver.maxResultSize","384m");
        try(JavaSparkContext sc=new JavaSparkContext(conf);
            PrintWriter out=new PrintWriter(System.getenv().getOrDefault("BD16_RESULT_DIR","results")+"/spark"+slots+".csv")){
            sc.setLogLevel("ERROR");
            Tracker tracker=new Tracker();
            sc.sc().addSparkListener(tracker);
            out.println("workload,stride,slots,repeat,stage,spark_id,stage_ms,tasks,executor_ms,cpu_ns,gc_ms,read_bytes,write_bytes,peak_bytes,spill_bytes,wall_ms,check");
            for(int stride: (TRANSFER ? ("1".equals(System.getenv("BD16_FULL")) ? new int[]{1} : new int[]{50,10,5}) : new int[]{50,10})){
                Input input=new Input(stride);
                for(int i=0;i<=repeats;i++){
                    for(int j=0;j<JOBS.length;j++){
                        String job=JOBS[(i+j)%JOBS.length];
                        String key=job+","+stride+","+slots+","+i;
                        long begin=System.nanoTime();
                        double check=run(sc,input,job);
                        double ms=(System.nanoTime()-begin)/1e6;
                        tracker.flush(sc,out,key,ms,check);
                        System.out.println(key+" "+Math.round(ms)+" ms");
                    }
                }
            }
        }
    }
}
