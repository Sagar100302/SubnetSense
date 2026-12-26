"""Build the starting RDF/XML OWL bank. Re-running replaces subnetting.owl."""
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = "https://example.org/subnetsense#"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
OWL = "http://www.w3.org/2002/07/owl#"
XSD = "http://www.w3.org/2001/XMLSchema#"
for prefix, url in [("rdf",RDF),("rdfs",RDFS),("owl",OWL),("ss",BASE),("xsd",XSD)]:
    ET.register_namespace(prefix,url)

def tag(ns,name): return "{"+ns+"}"+name
def uri(name): return BASE+name

TOPICS = [
    ("Prefix", "Prefix length and subnet masks", 1, "An IPv4 address has 32 bits. A /n prefix sets the first n mask bits to 1 and the rest to 0."),
    ("Membership", "Network membership", 2, "Two addresses belong to the same subnet if masking both addresses with the same prefix produces the same network address."),
    ("Capacity", "Usable host capacity", 3, "For conventional IPv4 subnets from /1 to /30, usable hosts = 2^(32 - prefix length) - 2. The network and broadcast addresses are reserved.")
]
# id, topic, role, question, 3 answers, correct 0-based index, explanation
QUESTIONS = [
 ("P0","Prefix","diagnostic","Which dotted-decimal subnet mask corresponds to /26?",["255.255.255.0","255.255.255.192","255.255.255.224"],1,"A /26 has 24 full mask bits plus two bits in the final octet: 128 + 64 = 192."),
 ("P1","Prefix","reinforce","A /24 prefix uses 24 one-bits. Which mask represents it?",["255.255.0.0","255.255.255.0","255.255.255.255"],1,"The first three octets are all ones and the fourth is zero, giving 255.255.255.0."),
 ("P2","Prefix","challenge","What prefix corresponds to the mask 255.255.255.240?",["/27","/28","/29"],1,"240 has binary representation 11110000. The first 24 bits plus four more give /28."),
 ("M0","Membership","diagnostic","Do 192.0.2.34 and 192.0.2.62 belong to the same /27 subnet?",["Yes, both are in 192.0.2.32/27","No, they belong to different /27 networks","Yes, both are in 192.0.2.0/27"],0,"A /27 has blocks of 32 addresses. Both .34 and .62 are within the .32 to .63 block."),
 ("M1","Membership","reinforce","What is the network address of 192.0.2.14/28?",["192.0.2.0","192.0.2.14","192.0.2.16"],0,"A /28 block contains 16 addresses; .14 is in the first block beginning at .0."),
 ("M2","Membership","challenge","Which address is in the same /26 subnet as 198.51.100.70?",["198.51.100.62","198.51.100.120","198.51.100.130"],1,"The .64/26 block ends at .127. Address .120 is inside it; .62 and .130 belong to other blocks."),
 ("C0","Capacity","diagnostic","How many usable host addresses does a conventional /27 subnet provide?",["32","30","62"],1,"There are 32 total addresses because 2^5 = 32, minus the network and broadcast addresses leaves 30."),
 ("C1","Capacity","reinforce","How many usable host addresses does a conventional /30 subnet provide?",["2","4","6"],0,"There are four total addresses (2^2). Two remain usable after reserving network and broadcast."),
 ("C2","Capacity","challenge","Which is the smallest conventional subnet that supports 50 usable hosts?",["/27","/26","/25"],1,"/27 provides 30 usable hosts, while /26 provides 62. /25 provides 126 but is larger than needed.")
]

def build(path=None):
    root=ET.Element(tag(RDF,"RDF"))
    ET.SubElement(root,tag(OWL,"Ontology"),{tag(RDF,"about"):BASE.rstrip("#")})
    def named(kind, ident):
        return ET.SubElement(root,tag(OWL,kind),{tag(RDF,"about"):uri(ident)})
    def ref(el,ns,prop,target):
        ET.SubElement(el,tag(ns,prop),{tag(RDF,"resource"):target})
    def literal(el,ns,prop,value,datatype="string"):
        ET.SubElement(el,tag(ns,prop),{tag(RDF,"datatype"):XSD+datatype}).text=str(value)
    for c in ["Topic","Exercise"]:
        named("Class",c)
    for prop,domain,range_ in [("assesses","Exercise","Topic"),("reinforcement","Topic","Exercise"),("extension","Topic","Exercise")]:
        el=named("ObjectProperty",prop)
        ref(el,RDFS,"domain",uri(domain)); ref(el,RDFS,"range",uri(range_))
    for prop,domain,datatype in [
        ("order","Topic","integer"),("reviewNote","Topic","string"),
        ("stage","Exercise","string"),("question","Exercise","string"),
        ("choiceA","Exercise","string"),("choiceB","Exercise","string"),("choiceC","Exercise","string"),
        ("answerIndex","Exercise","integer"),("explanation","Exercise","string")
    ]:
        el=named("DatatypeProperty",prop)
        ref(el,RDFS,"domain",uri(domain));ref(el,RDFS,"range",XSD+datatype)
    for ident,label,order,review in TOPICS:
        el=named("NamedIndividual",ident);ref(el,RDF,"type",uri("Topic"))
        literal(el,RDFS,"label",label);literal(el,BASE,"order",order,"integer");literal(el,BASE,"reviewNote",review)
        role_map={x[2]:x[0] for x in QUESTIONS if x[1]==ident}
        ref(el,BASE,"reinforcement",uri(role_map["reinforce"]));ref(el,BASE,"extension",uri(role_map["challenge"]))
    for ident,topic,role,q,choices,correct,explanation in QUESTIONS:
        el=named("NamedIndividual",ident);ref(el,RDF,"type",uri("Exercise"));ref(el,BASE,"assesses",uri(topic))
        literal(el,RDFS,"label",ident);literal(el,BASE,"stage",role);literal(el,BASE,"question",q)
        for prop,value in zip(["choiceA","choiceB","choiceC"],choices):literal(el,BASE,prop,value)
        literal(el,BASE,"answerIndex",correct,"integer");literal(el,BASE,"explanation",explanation)
    ET.indent(root)
    path=Path(path or Path(__file__).with_name("subnetting.owl"))
    ET.ElementTree(root).write(path,encoding="utf-8",xml_declaration=True)
    return path

if __name__=="__main__":
    print("Created",build())
