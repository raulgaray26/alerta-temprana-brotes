FROM apache/hadoop:3.4.3

USER root
RUN install -d -o hadoop -g users /var/lib/hadoop/name /var/lib/hadoop/data
COPY docker/hadoop/core-site.xml docker/hadoop/hdfs-site.xml /opt/hadoop/etc/hadoop/
COPY docker/hadoop/start-namenode.sh scripts/init-hdfs.sh /opt/proyecto/

ENV HADOOP_HEAPSIZE_MAX=512m
USER hadoop
ENTRYPOINT ["/usr/local/bin/dumb-init", "--"]
