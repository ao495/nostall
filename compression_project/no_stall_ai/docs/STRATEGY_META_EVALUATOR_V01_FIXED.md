Fixed scope:
- evaluate strategy_meta_report_v01 output
- output meta_assessment
- classify converging when one strategy dominates and drift does not increase
- classify diverging when stability decreases or average drift increases
- classify stable when drift variance is low and stability is steady
- classify insufficient_data when fewer than two meta points exist
- output meta_reason
- output dominant_strategy_id

Out of scope:
- auto deployment
- strategy deployment
- adoption
- rule update
- execution
- mutation
