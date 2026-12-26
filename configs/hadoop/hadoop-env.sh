# Cấu hình môi trường chạy cho Hadoop HDFS 3.4.1 (mục 5.1)
# Bắt buộc dùng JDK 11 cho Hadoop 3.4.1 (Spark 4.0.1 dùng riêng JDK 17 ở spark-env.sh)
export JAVA_HOME="${HOME}/opt/jdk-11/Contents/Home"
export HADOOP_HOME="${HOME}/opt/hadoop-3.4.1"

# Đặt log và PID vào thư mục bền ~/hdfs_data (tránh /tmp bị macOS tự dọn làm lỗi --daemon stop)
export HADOOP_LOG_DIR="${HOME}/hdfs_data/logs"
export HADOOP_PID_DIR="${HOME}/hdfs_data/pids"

# Giới hạn heap riêng cho từng daemon theo ngân sách RAM 16 GB của Mac 1
export HDFS_NAMENODE_OPTS="-Xmx1g"
export HDFS_DATANODE_OPTS="-Xmx1g"
