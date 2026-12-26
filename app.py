"""SubnetSense, local single-user tutor. Run python app.py."""
from dataclasses import dataclass
from html import escape
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs
from pathlib import Path
from ontology import Bank
import argparse

CONFIDENCE = {"low":"Unsure","medium":"Somewhat sure","high":"Very sure"}

@dataclass(frozen=True)
class Attempt:
    item: str
    topic: str
    stage: str
    choice: int
    confidence: str
    correct: bool
    reason: str
    next_item: str | None

class Tutor:
    def __init__(self,bank):
        self.bank=bank
        self.reset()
    def reset(self):
        self.index=0
        self.current=self.bank.topics[self.bank.order[0]].diagnostic
        self.history=[]
        self.result=None
    @property
    def done(self):return self.current is None
    def submit(self,item,choice,confidence):
        if self.done or self.result or item!=self.current or confidence not in CONFIDENCE: return False
        if type(choice)!=int or choice not in range(3): return False
        q=self.bank.exercises[item]; t=self.bank.topics[q.topic]; correct=choice==q.answer
        if q.stage=="diagnostic":
            if correct and confidence=="high":
                next_item=t.challenge;reason="Correct and very sure: try an extension to check transfer."
            elif correct:
                next_item=t.reinforce;reason="Correct but not fully confident: reinforce the idea before moving on."
            elif confidence=="high":
                next_item=t.reinforce;reason="Incorrect despite high confidence: revisit the rule and check understanding."
            else:
                next_item=t.reinforce;reason="Incorrect and not fully confident: review the rule with a simpler exercise."
        else:
            next_item=None;reason="Follow-up recorded. Continue to the next topic or review the final summary."
        self.result=Attempt(item,q.topic,q.stage,choice,confidence,correct,reason,next_item)
        self.history.append(self.result)
        return True
    def advance(self):
        if not self.result: return False
        if self.result.next_item:
            self.current=self.result.next_item
        else:
            self.index+=1
            self.current=self.bank.topics[self.bank.order[self.index]].diagnostic if self.index<len(self.bank.order) else None
        self.result=None
        return True
    def stats(self,stage):
        rows=[a for a in self.history if (a.stage=="diagnostic")== (stage=="diagnostic")]
        return sum(a.correct for a in rows),len(rows)
    def high_error_count(self):
        return sum(not a.correct and a.confidence=="high" for a in self.history)
    def topic_history(self,key):
        return [a for a in self.history if a.topic==key]

CSS = """
:root{--ink:#172333;--muted:#506176;--line:#d8e0ec;--blue:#2457d6;--bg:#f4f7fb;--good:#16653d}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--bg);font:16px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}header{background:#16263c;color:white;padding:18px max(22px,calc((100vw - 1180px)/2));display:flex;align-items:center;justify-content:space-between;gap:20px}header strong{font-size:25px;letter-spacing:-.8px}header span{font-size:13px;color:#bfcde0}
main{max-width:1180px;margin:28px auto;padding:0 20px;display:grid;grid-template-columns:minmax(0,1fr) 325px;gap:22px}.card{background:#fff;border:1px solid var(--line);border-radius:17px;padding:25px;box-shadow:0 6px 18px #17233308}.stack{display:grid;gap:17px}.badge{display:inline-block;border-radius:7px;padding:4px 10px;font-weight:650;font-size:13px;color:#244a9f;background:#eaf0ff}.muted{color:var(--muted);font-size:14px}h1{font-size:27px;line-height:1.3;margin:9px 0 20px}h2{font-size:18px;margin:0 0 14px}h3{font-size:16px;margin:14px 0 6px}
fieldset{border:0;padding:0;margin:0 0 19px;min-width:0}legend{font-weight:650;margin-bottom:9px}label.option{display:flex;align-items:center;gap:12px;padding:12px 14px;margin-bottom:9px;cursor:pointer;border:1px solid var(--line);border-radius:9px}label.option:has(input:checked){background:#eef3ff;border-color:#4774dc}input[type=radio]{accent-color:var(--blue);width:17px;height:17px;flex:none}.confidence{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}.confidence label{margin-bottom:0}.note{background:#eaf0ff;border:1px solid #d8e3ff;padding:14px 17px;border-radius:10px;margin:0 0 18px}.feedback{padding:16px;border-radius:10px;background:#fff4df;border:1px solid #f4d39a;margin-bottom:16px}.feedback.good{background:#eaf7ef;border-color:#b9dfc7}.feedback p{margin:5px 0}.action{background:var(--blue);color:white;padding:12px 18px;font-weight:650;border:0;border-radius:9px;font-size:15px;cursor:pointer}.secondary{background:#edf1f7;color:var(--ink)}button:focus-visible,input:focus-visible{outline:3px solid #efb64f;outline-offset:3px}
.metric-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}.metric{background:#f6f8fc;border:1px solid #e3e8f0;border-radius:10px;padding:12px}.metric strong{display:block;font-size:25px;color:#244a9f;line-height:1.15}.progress{height:8px;background:#e7edf5;border-radius:99px;overflow:hidden;margin:10px 0}.progress>span{display:block;background:#2457d6;height:100%}.topic{border-bottom:1px solid #e8edf4;padding:12px 0}.topic:last-child{border-bottom:0}.row{display:flex;justify-content:space-between;gap:12px;align-items:center}.status{font-size:13px;color:var(--muted);white-space:nowrap}.summary{width:100%;border-collapse:collapse;text-align:left;font-size:14px}.summary th,.summary td{padding:10px 8px;border-bottom:1px solid var(--line);vertical-align:top}.summary th{background:#f4f7fb}.table-wrap{overflow-x:auto}.footer{max-width:1180px;margin:0 auto;padding:0 20px 24px;color:var(--muted);font-size:13px}.error{color:#a22a21}
@media(max-width:850px){main{grid-template-columns:1fr}.confidence{grid-template-columns:1fr}header{flex-wrap:wrap}.card{padding:20px}}
"""

def render(tutor,error=""):
    e=escape;b=tutor.bank;dc,dt=tutor.stats("diagnostic");fc,ft=tutor.stats("followup")
    total=2*len(b.order);progress=round(100*len(tutor.history)/total)
    sidebar=f'<h2>Your session</h2><div class="metric-grid"><div class="metric"><strong>{dc}/{dt}</strong><small>Diagnostic</small></div><div class="metric"><strong>{fc}/{ft}</strong><small>Follow-up</small></div></div><div class="row" style="margin-top:17px"><b>Progress</b><span>{len(tutor.history)} of {total}</span></div><div role="progressbar" aria-label="Responses completed" aria-valuenow="{len(tutor.history)}" aria-valuemin="0" aria-valuemax="{total}" class="progress"><span style="width:{progress}%"></span></div>'
    for key in b.order:
        rows=tutor.topic_history(key)
        status="Completed" if len(rows)==2 else "In progress" if (rows or (tutor.current and b.exercises[tutor.current].topic==key)) else "Not started"
        sidebar+=f'<div class="topic"><div class="row"><b>{e(b.topics[key].label)}</b><span class="status">{status}</span></div><div class="muted">{sum(a.correct for a in rows)} correct / {len(rows)} answered</div></div>'
    sidebar+=f'<p><b>{tutor.high_error_count()}</b> high-confidence incorrect response(s)</p><p class="muted">Confidence is self-reported. Scores are practice evidence, not certified mastery.</p><form method="post"><button class="action secondary" name="action" value="reset">Restart session</button></form>'
    if tutor.done:
        rows=""
        for key in b.order:
            a,z=tutor.topic_history(key)
            rows+=f'<tr><td>{e(b.topics[key].label)}</td><td>{"Correct" if a.correct else "Incorrect"}<br>{e(CONFIDENCE[a.confidence])}</td><td>{e(z.stage.capitalize())}<br>{"Correct" if z.correct else "Incorrect"}</td><td>{e(a.reason)}</td></tr>'
        content='<span class="badge">Session complete</span><h1>Review your learning</h1><p>Compare the initial responses with the follow-up exercises. Revisit any topic where confidence and correctness did not match.</p><div class="table-wrap"><table class="summary"><thead><tr><th>Topic</th><th>Diagnostic</th><th>Follow-up</th><th>Reason for route</th></tr></thead><tbody>'+rows+'</tbody></table></div><p class="muted">The selected path tests immediate understanding, not long-term retention.</p>'
    else:
        q=b.exercises[tutor.current];topic=b.topics[q.topic]
        stage={"diagnostic":"Diagnostic check","reinforce":"Reinforcement practice","challenge":"Extension challenge"}[q.stage]
        content=f'<span class="badge">Topic {tutor.index+1} of {len(b.order)} · {stage}</span><p class="muted">{e(topic.label)}</p><h1>{e(q.question)}</h1>'
        if q.stage=="reinforce": content+=f'<div class="note"><b>Review the rule</b><br>{e(topic.review)}</div>'
        if q.stage=="challenge": content+='<p class="muted">Apply the idea to a new example without a worked hint.</p>'
        if error:content+=f'<p class="error" role="alert">{e(error)}</p>'
        if tutor.result:
            a=tutor.result
            content+=f'<div class="feedback {"good" if a.correct else ""}" role="status"><b>{"Correct" if a.correct else "Not quite"}</b><p>Your answer: {e(q.choices[a.choice])}</p><p>Correct answer: {e(q.choices[q.answer])}</p><p>{e(q.explanation)}</p></div><div class="note"><b>Why this next activity?</b><p>{e(a.reason)}</p></div><form method="post"><button class="action" name="action" value="advance">Continue</button></form>'
        else:
            choices="".join(f'<label class="option"><input type="radio" name="choice" value="{i}" required><span>{e(x)}</span></label>' for i,x in enumerate(q.choices))
            confidence="".join(f'<label class="option"><input type="radio" name="confidence" value="{v}" required><span>{e(label)}</span></label>' for v,label in CONFIDENCE.items())
            content+=f'<form method="post"><input type="hidden" name="item" value="{e(q.id)}"><fieldset><legend>Select one answer</legend>{choices}</fieldset><fieldset><legend>How confident are you?</legend><div class="confidence">{confidence}</div></fieldset><button class="action" name="action" value="answer">Check answer</button></form>'
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>SubnetSense</title><style>{CSS}</style></head><body><header><strong>SubnetSense</strong><span>IPv4 learning lab · Confidence-aware practice</span></header><main><section class="card">{content}</section><aside class="card">{sidebar}</aside></main><div class="footer">Local educational prototype · Conventional IPv4 subnets · No accounts or persistent learner data</div></body></html>'

class Handler(BaseHTTPRequestHandler):
    tutor=None
    def send_page(self,error="",status=200):
        data=render(self.tutor,error).encode("utf-8")
        self.send_response(status);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path!="/": self.send_error(404);return
        self.send_page()
    def do_POST(self):
        if self.path!="/": self.send_error(404);return
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=4096:raise ValueError()
            p=parse_qs(self.rfile.read(size).decode("utf-8"));single=lambda k:p.get(k,[""])[0]
            action=single("action")
            if action=="answer":ok=self.tutor.submit(single("item"),int(single("choice")),single("confidence"))
            elif action=="advance":ok=self.tutor.advance()
            elif action=="reset":self.tutor.reset();ok=True
            else:ok=False
            if not ok: self.send_page("Invalid or repeated action. Choose an answer and confidence for the current activity.",400);return
        except (ValueError,UnicodeError): self.send_page("Invalid submission.",400);return
        self.send_response(303);self.send_header("Location","/");self.end_headers()

def main():
    ap=argparse.ArgumentParser(description="Run SubnetSense on your computer.")
    ap.add_argument("--port",type=int,default=8890);ap.add_argument("--ontology",type=Path,default=Path(__file__).with_name("subnetting.owl"))
    args=ap.parse_args()
    Handler.tutor=Tutor(Bank(args.ontology))
    server=HTTPServer(("127.0.0.1",args.port),Handler)
    print(f"SubnetSense is running: http://127.0.0.1:{args.port}/",flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt: print("\nStopped.")
    finally:server.server_close()
if __name__=="__main__":main()
