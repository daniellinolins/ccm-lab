"""Pure validation and state invariants; no live DB or model needed."""
import base64, unittest, sys
from datetime import date
sys.path.insert(0,"/app")
from conference import BusinessError
from library_docs import upload_fields, extract_chunks, publication_end, MAX_FILE
from retrieval import filters
from jobs import validate, JobError

def body():
    return dict(document_id="LAB-UP-TEST",title="Protocolo Aurora",area="ALL",version="1.0",valid_from="2028-01-01",valid_to=None,filename="aurora.md",content_base64=base64.b64encode("DOCUMENTO FICTÍCIO\n\n## Regra\nCódigo AURORA-VERDE.".encode()).decode(),confirm=True)
class Tests(unittest.TestCase):
    def test_extract_markdown(self):
        d=upload_fields(body())
        pages,empty,chunks=extract_chunks(d["raw"],d["filename"])
        self.assertIsNone(pages)
        self.assertEqual(chunks[-1].section,"Regra")
        self.assertIn("AURORA-VERDE",chunks[-1].content)
    def test_invalid_uploads(self):
        for changes in ({"confirm":False},{"document_id":"LAB-FAR"},{"area":"TEST"},{"version":"1"},{"valid_to":"2027-01-01"},{"filename":"../a.md"},{"content_base64":"!!!"},{"content_base64":base64.b64encode(b"a"*(MAX_FILE+1)).decode()},{"filename":"a.pdf"},{"extra":1}):
            with self.subTest(changes=list(changes)):
                with self.assertRaises(BusinessError):upload_fields(body()|changes)
    def test_marker(self):
        with self.assertRaises(BusinessError):extract_chunks(b"not a fictional document","a.txt")
    def test_immutable_temporal_intervals(self):
        a,b=date(2028,1,1),date(2029,1,1)
        self.assertEqual(publication_end(a,None,b),date(2028,12,31))
        self.assertIsNone(publication_end(a,date(2028,6,1),b))
        for end,start in [(None,a),(b,b)]:
            with self.assertRaises(BusinessError):publication_end(a,end,start)
    def test_retrieval_published_only(self):
        sql,params=filters("ALL","synthetic","public_demo","2028-06-01",document_id="LAB-UP-TEST")
        self.assertIn("v.publication_state='published'",sql)
        self.assertIn("d.id=%s",sql);self.assertEqual(params[-1],"LAB-UP-TEST")
        with self.assertRaises(ValueError):filters("ALL","synthetic","public_demo","2028-06-01",document_id="' OR 1=1")
    def test_targeted_job(self):
        q={"question":"Qual o código?","scope":"ALL","as_of":"2028-06-01","document_id":"LAB-UP-TEST"}
        self.assertEqual(validate("knowledge",q)["document_id"],q["document_id"])
        with self.assertRaises(JobError):validate("knowledge",q|{"document_id":"../a"})
if __name__=="__main__":unittest.main(verbosity=2)
