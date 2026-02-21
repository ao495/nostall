# PDCA Dashboard 使用方法

## 起動方法

```bash
streamlit run pdca_dashboard.py
```

ブラウザが自動的に開き、以下のグラフが表示されます：

1. **Commander別ELO推移** - 時間軸でのELO変化
2. **残差ヒストグラム** - Residualの分布
3. **Mini採択率** - 各Miniの使用頻度
4. **Response Quality時系列** - 品質の推移
5. **BADPattern発生ヒートマップ** - Commander×MiniのBADPattern発生状況
6. **ELO調整タイミング** - Improvementログの発火タイミング

## 統計情報

サイドバーに以下が表示されます：
- Execution/Evaluation/Improvementログの件数
- Commander別のELOと成功率

## 要件

- streamlit
- plotly
- pandas

インストール：
```bash
pip install streamlit plotly pandas
```



