from collections import Counter
import string
PUNCT=str.maketrans('','',string.punctuation)
def norm(s):
    return ' '.join(x for x in s.casefold().translate(PUNCT).split() if x not in ('a','an','the'))
def metric(s,refs):
    if not s:return False,0.
    a=norm(s).split()
    def score(r):
        b=norm(r).split()
        overlap=sum((Counter(a)&Counter(b)).values())
        return a==b,(2*overlap/(len(a)+len(b)) if a and b else 0.)
    return max(score(r) for r in refs)
