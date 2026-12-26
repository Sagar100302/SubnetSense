import unittest,tempfile,ipaddress
import xml.etree.ElementTree as ET
from pathlib import Path
from app import Tutor,render
from ontology import Bank
from build_ontology import BASE,RDF,RDFS,OWL,build

class TutorTests(unittest.TestCase):
    def setUp(self):
        self.bank=Bank()
        self.tutor=Tutor(self.bank)
    def test_bank(self):
        self.assertEqual(self.bank.order,["Prefix","Membership","Capacity"])
        self.assertEqual(len(self.bank.exercises),9)
    def test_confident_correct_extension(self):
        t=self.tutor;self.assertTrue(t.submit("P0",1,"high"))
        self.assertEqual(t.result.next_item,"P2")
        self.assertTrue(t.advance());self.assertEqual(t.current,"P2")
    def test_correct_unsure_reinforcement(self):
        self.tutor.submit("P0",1,"low")
        self.assertEqual(self.tutor.result.next_item,"P1")
        self.assertIn("not fully confident",self.tutor.result.reason)
    def test_correct_medium_reinforcement(self):
        self.tutor.submit("P0",1,"medium")
        self.assertEqual(self.tutor.result.next_item,"P1")
    def test_wrong_high_confidence(self):
        t=self.tutor;t.submit("P0",0,"high")
        self.assertEqual(t.high_error_count(),1);self.assertEqual(t.result.next_item,"P1")
        self.assertIn("despite high confidence",t.result.reason)
    def test_wrong_low_confidence(self):
        t=self.tutor;t.submit("P0",2,"low")
        self.assertEqual(t.high_error_count(),0);self.assertEqual(t.result.next_item,"P1")
    def test_scoring_separate(self):
        t=self.tutor;t.submit("P0",0,"high");t.advance()
        t.submit("P1",1,"high")
        self.assertEqual(t.stats("diagnostic"),(0,1));self.assertEqual(t.stats("followup"),(1,1))
        t.advance();self.assertEqual(t.current,"M0")
    def test_followup_wrong_terminates_branch(self):
        t=self.tutor;t.submit("P0",1,"low");t.advance();t.submit("P1",0,"high")
        self.assertIsNone(t.result.next_item);t.advance();self.assertEqual(t.current,"M0")
    def test_invalid_and_stale_submissions(self):
        t=self.tutor
        for args in [("M0",0,"high"),("P0",3,"low"),("P0",1,""),("P0","1","high")]:
            self.assertFalse(t.submit(*args))
        self.assertFalse(t.advance());self.assertEqual(len(t.history),0)
    def test_duplicate(self):
        t=self.tutor;t.submit("P0",1,"high");self.assertFalse(t.submit("P0",1,"high"))
        self.assertEqual(len(t.history),1)
    def test_all_correct_completion(self):
        t=self.tutor
        for _ in range(6):
            q=self.bank.exercises[t.current];self.assertTrue(t.submit(q.id,q.answer,"high"));t.advance()
        self.assertTrue(t.done);self.assertEqual(t.stats("diagnostic"),(3,3))
        self.assertEqual(t.stats("followup"),(3,3));self.assertIn("Session complete",render(t))
    def test_multiple_routes_and_reset(self):
        t=self.tutor
        for _ in range(3):
            q=self.bank.exercises[t.current];t.submit(q.id,0,"low");t.advance()
            self.assertEqual(self.bank.exercises[t.current].stage,"reinforce")
            q=self.bank.exercises[t.current];t.submit(q.id,q.answer,"high");t.advance()
        self.assertTrue(t.done);self.assertEqual(len(t.history),6);t.reset()
        self.assertEqual(t.current,"P0");self.assertEqual(t.stats("diagnostic"),(0,0));self.assertIsNone(t.result)
    def test_malformed_bank(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=build(Path(tmp)/"bad.owl");tree=ET.parse(p)
            for element in tree.getroot():
                if element.get("{"+RDF+"}about")==BASE+"P0":
                    element.remove(element.find("{"+BASE+"}answerIndex"))
            tree.write(p,encoding="utf-8",xml_declaration=True)
            with self.assertRaises(ValueError):Bank(p)
    def test_annotation_tolerance(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=build(Path(tmp)/"annotated.owl");tree=ET.parse(p)
            # Model a harmless class annotation edit, not actual Protégé validation.
            for element in tree.getroot():
                if element.get("{"+RDF+"}about")==BASE+"Topic":
                    ET.SubElement(element,"{"+RDFS+"}comment").text="A subnetting learning topic."
            tree.write(p,encoding="utf-8",xml_declaration=True)
            self.assertEqual(len(Bank(p).exercises),9)
    def test_network_answer_keys(self):
        # Independently verify the numerical/address examples using ipaddress.
        b=self.bank.exercises
        self.assertEqual(b["P0"].choices[b["P0"].answer],str(ipaddress.IPv4Network("0.0.0.0/26").netmask))
        self.assertEqual(b["P1"].choices[b["P1"].answer],str(ipaddress.IPv4Network("0.0.0.0/24").netmask))
        self.assertEqual(b["P2"].choices[b["P2"].answer],"/"+str(ipaddress.IPv4Network("0.0.0.0/255.255.255.240").prefixlen))
        net=ipaddress.IPv4Network("192.0.2.34/27",strict=False)
        self.assertEqual(str(net),"192.0.2.32/27");self.assertIn(ipaddress.IPv4Address("192.0.2.62"),net);self.assertEqual(b["M0"].answer,0)
        self.assertEqual(b["M1"].choices[b["M1"].answer],str(ipaddress.IPv4Network("192.0.2.14/28",strict=False).network_address))
        net=ipaddress.IPv4Network("198.51.100.70/26",strict=False)
        self.assertEqual([i for i,v in enumerate(b["M2"].choices) if ipaddress.IPv4Address(v) in net],[b["M2"].answer])
        for q,prefix in [("C0",27),("C1",30)]:
            self.assertEqual(int(b[q].choices[b[q].answer]),ipaddress.IPv4Network(f"0.0.0.0/{prefix}").num_addresses-2)
        eligible=[p for p in (27,26,25) if 2**(32-p)-2>=50]
        self.assertEqual(b["C2"].choices[b["C2"].answer],"/"+str(max(eligible)))

if __name__=="__main__":unittest.main(verbosity=2)
