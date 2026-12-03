"""Offline catalogue builders for explicitly approved local provider exports.

Never map a WordNet synset from its spelling. A release-specific reviewed
synset-to-native alignment is required. VerbNet frame alignments are similarly
explicit. Unmapped records are lookup candidates, not imported facts.
"""
import argparse
from collections import defaultdict
from contextlib import contextmanager
import gzip
import json
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as ET
from .reference_learning import ReferenceLibrary, _word, _canonical


@contextmanager
def _open(path, mode):
    with (gzip.open(path,mode) if str(path).endswith('.gz') else open(path,mode)) as stream:yield stream


def wiktionary(path, *, release, edition='simple'):
    """Wiktextract JSONL: explicit form-of and tags, no gloss guessing.

    Use a complete English export of the selected edition. Non-past verbal
    analyses and other POS records are indexed too, so they can veto a lesson.
    A participle alone is not evidence of a finite past form.
    """
    if edition not in {'simple','en'}:raise ValueError('unsupported_dictionary_edition')
    with _open(path,'rt') as stream:
        for line in stream:
            entry=json.loads(line);key=entry.get('word','').casefold()
            if entry.get('lang_code')!='en' or not _word(key):continue
            pos=entry.get('pos','unresolved');url='https://'+edition+'.wiktionary.org/wiki/'+quote(key.replace(' ','_'))
            for sense in entry.get('senses') or [{}]:
                tags=set(sense.get('tags',[]));bases={v.get('word','').casefold() for v in sense.get('form_of',[]) if isinstance(v,dict)}
                record={'provider':'wiktionary','key':key,'url':url,'relation':'candidate','pos':pos,
                        'release':release,'evidence':_canonical({'form_of':sorted(bases),'tags':sorted(tags),'pos':pos})}
                if pos=='verb' and len(bases)==1 and _word(next(iter(bases))):
                    base=next(iter(bases));record['lemma']=base
                    if 'past' in tags and not tags.intersection({'participle','present','infinitive','future','conditional','subjunctive'}):
                        record.update(relation='past_form',base=base,coverage='all_verb_analyses')
                    elif 'past' in tags and 'participle' in tags:
                        record['form']='past_participle'
                yield record


def _tag(node):return node.tag.rsplit('}',1)[-1]


def wordnet(path, *, release, alignment):
    """WN-LMF (XML or XML.gz). A complete noun sense set must agree on one
    reviewed nearest native ancestor; incomplete paths remain candidates.
    """
    if not isinstance(alignment,dict) or any(not isinstance(k,str) or not _word(v) for k,v in alignment.items()):raise ValueError('invalid_synset_alignment')
    lemmas=defaultdict(set);parents={}
    with _open(path,'rb') as stream:
        for _,node in ET.iterparse(stream,events=('end',)):
            name=_tag(node)
            if name=='LexicalEntry':
                lemma=next((c for c in node if _tag(c)=='Lemma'),None)
                if lemma is not None and lemma.get('partOfSpeech')=='n':
                    key=lemma.get('writtenForm','').casefold()
                    if _word(key):lemmas[key].update(c.get('synset') for c in node if _tag(c)=='Sense' and c.get('synset'))
                node.clear()
            elif name=='Synset':
                parents[node.get('id')]=[c.get('target') for c in node if _tag(c)=='SynsetRelation' and c.get('relType')=='hypernym' and c.get('target')]
                node.clear()
    cache={}
    def nearest(sense):
        if sense in cache:return cache[sense]
        seen=set();front={sense};found=set()
        # Complete depth-limited traversal to the first reviewed alignment.
        for _ in range(32):
            if not front:break
            found={alignment[x] for x in front if x in alignment}
            if found:break
            seen.update(front);front={y for x in front for y in parents.get(x,())}-seen
        cache[sense]=found;return found
    for key,senses in lemmas.items():
        matches=[nearest(s) for s in sorted(senses)]
        record={'provider':'wordnet','key':key,'url':'https://en-word.net/downloads','release':release,'relation':'candidate',
                'evidence':_canonical({'senses':sorted(senses),'aligned_ancestors':[sorted(x) for x in matches]})}
        # Deliberately do not convert a single matching sense into a word-wide edge.
        if matches and len(matches[0])==1 and all(x==matches[0] for x in matches):
            record.update(relation='taxonomy',parent=next(iter(matches[0])),coverage='all_noun_senses')
        yield record


def verbnet(directory, *, release, alignment):
    """VerbNet XML. The approval key is class + frame syntax + predicate set,
    not a word. Unaligned frames remain native learning requests.
    """
    if not isinstance(alignment,dict):raise ValueError('invalid_frame_alignment')
    for path in sorted(Path(directory).glob('*.xml')):
        root=ET.parse(path).getroot()
        for cls in root.iter():
            if _tag(cls) not in {'VNCLASS','VNSUBCLASS'}:continue
            class_id=cls.get('ID','');members=[x.get('name','').casefold().replace('_',' ') for x in cls.findall('./MEMBERS/MEMBER')]
            for frame in cls.findall('./FRAMES/FRAME'):
                syntax=[('V' if _tag(x)=='VERB' else x.get('value',_tag(x))) for x in frame.findall('./SYNTAX/*')]
                preds=[]
                for pred in frame.findall('./SEMANTICS/PRED'):
                    args=[x.get('value','') for x in pred.findall('./ARGS/ARG')]
                    term=pred.get('value','')+'('+','.join(args)+')'
                    if pred.get('bool') in {'!','false','False','0'}:term='not('+term+')'
                    preds.append(term)
                signature=_canonical({'class':class_id,'syntax':syntax,'predicates':sorted(preds)})
                for key in members:
                    if not _word(key):continue
                    record={'provider':'verbnet','key':key,'url':'https://verbs.colorado.edu/verb-index/','release':release,'relation':'verb_frame',
                            'sense':class_id,'syntax':syntax,'predicates':preds,'evidence':signature}
                    if signature in alignment:record['role_alignment']=alignment[signature]
                    yield record


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output');p.add_argument('--reviewed-json',action='append',default=[])
    p.add_argument('--wiktionary');p.add_argument('--edition',default='simple');p.add_argument('--wordnet');p.add_argument('--verbnet');p.add_argument('--synset-alignment');p.add_argument('--frame-alignment');p.add_argument('--release',required=True);a=p.parse_args()
    def records():
        for path in a.reviewed_json:yield from json.loads(Path(path).read_text())
        if a.wiktionary:yield from wiktionary(a.wiktionary,release=a.release,edition=a.edition)
        if a.wordnet:yield from wordnet(a.wordnet,release=a.release,alignment=json.loads(Path(a.synset_alignment).read_text()) if a.synset_alignment else {})
        if a.verbnet:yield from verbnet(a.verbnet,release=a.release,alignment=json.loads(Path(a.frame_alignment).read_text()) if a.frame_alignment else {})
    ReferenceLibrary.build(a.output,records())


if __name__=='__main__':main()
