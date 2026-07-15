import json, os

base = 'pipeline_data/scraped'
if os.path.exists(base):
    for d in os.listdir(base):
        p = os.path.join(base, d)
        if os.path.isdir(p):
            files = [f for f in os.listdir(p) if f.endswith('.png') or f.endswith('.jpg')]
            print(f'  scraped/{d}: {len(files)} files')

dataset_base = 'pipeline_data/dataset'
if os.path.exists(dataset_base):
    for d in os.listdir(dataset_base):
        dp = os.path.join(dataset_base, d)
        if os.path.isdir(dp):
            meta = os.path.join(dp, 'dataset.json')
            if os.path.exists(meta):
                with open(meta, encoding='utf-8') as f:
                    data = json.load(f)
                print(f'  dataset/{d}: {data["total_pairs"]} pairs')
            else:
                src = os.path.join(dp, 'source')
                tgt = os.path.join(dp, 'target')
                sc = len(os.listdir(src)) if os.path.exists(src) else 0
                tc = len(os.listdir(tgt)) if os.path.exists(tgt) else 0
                print(f'  dataset/{d}: source={sc}, target={tc}')
