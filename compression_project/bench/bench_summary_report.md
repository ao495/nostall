# モード別ベンチマーク結果

## 数値表

| mode      |   total |   success_rate |   avg_compression |   throughput_rps |
|:----------|--------:|---------------:|------------------:|-----------------:|
| auto      |    1000 |           74.3 |          0.801613 |          3618.97 |
| extreme   |    1000 |           75   |          0.788905 |          6452.2  |
| hybrid    |    1000 |          100   |          0.927146 |          3716.36 |
| hybrid_v2 |    1000 |           96.6 |          0.997022 |          2057.03 |
| standard  |    1000 |           96.6 |          0.94421  |          8017.57 |

## グラフ

### 成功率
![](plots/mode_success_rate.png)

### 平均圧縮率
![](plots/mode_avg_compression.png)

### スループット
![](plots/mode_throughput.png)

## Recovery Success Rate

This plot shows the percentage of failed cases successfully recovered by fallback strategies over time.

![](plots/recovery_rate_plot.png)

