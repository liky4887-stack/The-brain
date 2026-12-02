import json,glob,sys
d0=sys.argv[1]
for f in sorted(glob.glob(d0+'/CLM-*.json')):
    d=json.load(open(f));c=d['checker']
    print(f.split('/')[-1][:6],d['J_K_T'],d['wall_s'],'over',c['cells_over_capacity'],'chg',c['changeover_hours_in_plan'],c['changeover_hours_part_index_order'],c['changeover_hours_random_order_mean_200'],'short_final',c['final_shortfall_units'],'/',c['required_units_total'],'srcmetric',c.get('source_metric_total_shortage_sum_over_parts_periods'),'prob',len(d['engine_problems']),str(d['bucket'].get('status'))[:22])
