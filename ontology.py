"""Read the explicit assertions of the project's RDF/XML OWL bank.

This is a deliberately scoped RDF/XML reader, not a general RDF parser or
OWL reasoner. It supports named resources, typed nodes and rdf:Description.
Save the ontology from Protégé using RDF/XML syntax.
"""
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin
import xml.etree.ElementTree as ET
from build_ontology import BASE,RDF,RDFS,OWL

@dataclass(frozen=True)
class Exercise:
    id: str
    topic: str
    stage: str
    question: str
    choices: tuple
    answer: int
    explanation: str

@dataclass(frozen=True)
class Topic:
    id: str
    label: str
    order: int
    review: str
    diagnostic: str
    reinforce: str
    challenge: str

class Bank:
    def __init__(self,path=None):
        path=Path(path or Path(__file__).with_name("subnetting.owl"))
        root=ET.parse(path).getroot()
        if root.tag!="{"+RDF+"}RDF": raise ValueError("Save the ontology in RDF/XML format.")
        document_base=root.get("{http://www.w3.org/XML/1998/namespace}base",BASE.rstrip("#"))
        records={}
        def full(value): return urljoin(document_base,value)
        def uri(ns,name): return "{"+ns+"}"+name
        def add(s,p,v): records.setdefault(s,{}).setdefault(p,[]).append(v)
        for element in root:
            s=element.get(uri(RDF,"about"))
            if s is None: continue
            s=full(s)
            if element.tag not in [uri(RDF,"Description"),uri(OWL,"NamedIndividual")]:
                if element.tag.startswith("{"): ns,local=element.tag[1:].split("}",1); add(s,uri(RDF,"type"),ns+local)
            for child in element:
                resource=child.get(uri(RDF,"resource"))
                if resource is not None: value=full(resource)
                elif len(child)==0: value=child.text or ""
                else: continue
                add(s,child.tag,value)
        def ids(cls):
            return sorted(s for s,p in records.items() if BASE+cls in p.get(uri(RDF,"type"),[]))
        def one(s,prop,ns=BASE):
            values=list(dict.fromkeys(records[s].get(uri(ns,prop),[])))
            if len(values)!=1 or not values[0].strip(): raise ValueError(f"{s}: expected one nonempty {prop}")
            return values[0]
        def local(value):
            if not value.startswith(BASE) or not value[len(BASE):]: raise ValueError("Unexpected identifier: "+value)
            return value[len(BASE):]
        self.exercises={}
        for s in ids("Exercise"):
            q=Exercise(local(s),local(one(s,"assesses")),one(s,"stage"),one(s,"question"),
                       tuple(one(s,p) for p in ("choiceA","choiceB","choiceC")),int(one(s,"answerIndex")),one(s,"explanation"))
            if q.stage not in {"diagnostic","reinforce","challenge"} or not 0<=q.answer<3 or len(set(q.choices))!=3:
                raise ValueError("Invalid exercise "+q.id)
            self.exercises[q.id]=q
        self.topics={}
        for s in ids("Topic"):
            key=local(s); diag=[q.id for q in self.exercises.values() if q.topic==key and q.stage=="diagnostic"]
            if len(diag)!=1: raise ValueError("Expected one diagnostic for "+key)
            topic=Topic(key,one(s,"label",RDFS),int(one(s,"order")),one(s,"reviewNote"),diag[0],
                        local(one(s,"reinforcement")),local(one(s,"extension")))
            for qid,role in [(topic.reinforce,"reinforce"),(topic.challenge,"challenge")]:
                q=self.exercises.get(qid)
                if not q or q.topic!=key or q.stage!=role: raise ValueError("Invalid route "+key)
            self.topics[key]=topic
        if not self.topics or len({t.order for t in self.topics.values()})!=len(self.topics):
            raise ValueError("Topics missing or duplicate ordering")
        if any(q.topic not in self.topics for q in self.exercises.values()): raise ValueError("Unknown topic")
        self.order=sorted(self.topics,key=lambda t:self.topics[t].order)
