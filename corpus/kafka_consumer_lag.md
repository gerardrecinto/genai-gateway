# Kafka consumer lag

Consumer lag usually means partitions are spread unevenly across the consumer group. Run kafka-consumer-groups.sh with the describe flag to see which consumer owns which partition.

When a few brokers lead most partitions, add brokers and then reassign partitions or run a preferred leader election. Compare the highest and lowest LeaderCount per broker in CloudWatch to measure the imbalance.

Disk is the next limit. Expand broker storage before usage passes about 80 percent, because a full disk takes the broker out of the cluster.
