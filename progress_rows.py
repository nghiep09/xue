"""Scores and completion are separate; never infer completion from accuracy."""
def save_result(state, group, key, score):
    scores=state.setdefault(group,{})
    scores[key]=max(scores.get(key,0),max(0,min(100,round(score))))

def result(state,group,key):
    scores=state.get(group,{})
    return scores.get(key,0),key in scores

def aggregate(state,group,keys):
    keys=list(keys)
    if not keys:return 0,False
    scores=state.get(group,{})
    return round(100*sum(k in scores for k in keys)/len(keys)),all(k in scores for k in keys)

def word_result(state,key):
    score,done=result(state,'word_best',key)
    if done:return score,done
    r=state.get('word_progress',{}).get(key,{})
    n=r.get('attempts',0)
    return (round(100*r.get('correct',0)/n) if n else 0),False
