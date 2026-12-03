import json,sys
for f in sys.argv[1:]:
    r=json.load(open(f)); c=r['checker']
    print(f.split('/')[-1],'items',r['items'],'lines',r['demand_lines'],'days',r['days'],'wall',r['wall_s'],'ratio',r['pooled_ratio'],'| bucket',r['bucket']['status'][:26],'gap',r['bucket']['mip_gap'])
    print('  problems',r['engine_problems'],'lots',r['n_lots'],'overcap',c['cells_over_capacity'],'req',c['required_units_total'],'short',c['final_shortfall_units'])
    u=c['minutes_used_total']; p=c['changeover_min_in_plan']
    print('  used',u,'chg plan',p,'index',c['changeover_min_component_index_order'],'rnd mean',c['changeover_min_random_mean_200'],'rnd range',c['changeover_min_random_min_max'])
    print('  share of used: plan %.2f%%  index %.2f%%  random %.2f%%; 26.6%% of plan chg = %.1f min = %.2f%% of used'%(100*p/u,100*c['changeover_min_component_index_order']/u,100*c['changeover_min_random_mean_200']/u,0.266*p,100*0.266*p/u))
