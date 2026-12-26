# Cấu hình môi trường cho Apache Spark 4.0.1 Standalone (mục 5.1 & 6.1)
# Bắt buộc dùng JDK 17 cho Spark 4.0.1 (tách riêng với JDK 11 của Hadoop 3.4.1)
export JAVA_HOME="${HOME}/opt/jdk-17/Contents/Home"
export SPARK_HOME="${HOME}/opt/spark-4.0.1"
export HADOOP_CONF_DIR="${HOME}/opt/hadoop-3.4.1/etc/hadoop"

# Symlink không dấu cách trỏ vào retail_market/.venv (Python 3.12.12 + pyarrow + lxml + pyspark)
export PYSPARK_PYTHON="${HOME}/opt/retail-venv/bin/python"
export PYSPARK_DRIVER_PYTHON="${HOME}/opt/retail-venv/bin/python"

# Địa chỉ Master & IP cục bộ (test Mac 1 dùng 127.0.0.1; khi ghép Mac 2 đổi theo IP/hostname thật)
export SPARK_MASTER_HOST="127.0.0.1"
export SPARK_MASTER_PORT="7077"
export SPARK_MASTER_WEBUI_PORT="8080"
export SPARK_LOCAL_IP="127.0.0.1"

# Ngân sách tài nguyên Worker 1 trên Mac 1 (RAM 16 GB: chừa chỗ cho OS, NN 1g, DN 1g, Driver 2g)
export SPARK_WORKER_CORES="2"
export SPARK_WORKER_MEMORY="3g"

# Thư mục log, PID, work và spill/shuffle bền (tách khỏi /tmp và data/ của crawler)
export SPARK_LOG_DIR="${HOME}/spark_data/logs"
export SPARK_PID_DIR="${HOME}/spark_data/pids"
export SPARK_WORKER_DIR="${HOME}/spark_data/work"
export SPARK_LOCAL_DIRS="${HOME}/spark_data/tmp"
