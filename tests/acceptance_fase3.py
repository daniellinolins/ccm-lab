"""Real database tests and local model inference."""
import hashlib
import json
import sys
import unittest
import numpy as np
sys.path.insert(0,"/app")
from embeddings import DIM, MODEL_ID, Embedder, connect, sha
from retrieval import vector_search, keyword_search


class RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn=connect()
        cls.model=Embedder()
        cls.vector,_,_=cls.model.encode(["qual o teto fictício do medicamento"],kind="query")[0]

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def sql(self,q,args=()):
        with self.conn.cursor() as c:
            c.execute(q,args)
            return c.fetchall()

    def test_complete_index_and_dims(self):
        self.assertEqual(self.sql("SELECT count(*),min(vector_dims(embedding)),max(vector_dims(embedding)) FROM chunk_embedding e JOIN document_chunk c ON c.id=e.chunk_id JOIN document_version v ON v.id=c.document_version_id WHERE model_id=%s AND v.document_id NOT LIKE 'LAB-UP-%%'",(MODEL_ID,)),[(860,DIM,DIM)])
        self.assertEqual(self.sql("""SELECT count(*) FROM document_chunk c JOIN document_version v ON v.id=c.document_version_id LEFT JOIN chunk_embedding e
            ON e.chunk_id=c.id AND e.model_id=%s WHERE e.chunk_id IS NULL AND v.publication_state='published'""",(MODEL_ID,)),[(0,)])

    def test_content_hash(self):
        rows=self.sql("""SELECT c.content,e.content_sha256 FROM document_chunk c
            JOIN chunk_embedding e ON e.chunk_id=c.id WHERE e.model_id=%s""",(MODEL_ID,))
        self.assertTrue(all(sha(text)==digest for text,digest in rows))

    def test_model_inference(self):
        self.assertEqual(self.vector.shape,(DIM,))
        self.assertAlmostEqual(float(np.linalg.norm(self.vector)),1,places=5)
        other,_,_=self.model.encode(["floresta tropical e clima"],kind="query")[0]
        self.assertFalse(np.allclose(self.vector,other))

    def test_temporal_and_area_filters(self):
        for day,version in [("2026-12-10","1.0"),("2027-01-12","2.0")]:
            rows=vector_search(self.conn,self.vector,"FAR","synthetic","public_demo",day,5,document_id="LAB-FAR")
            self.assertEqual(len(rows),5)
            self.assertTrue(all(r["document_id"]=="LAB-FAR" and r["version"]==version and r["area"]=="FAR" for r in rows))
            self.assertEqual([r["score"] for r in rows],sorted([r["score"] for r in rows],reverse=True))

    def test_keyword_version_and_section(self):
        rows=keyword_search(self.conn,"1400","FAR","synthetic","public_demo","2027-01-12",5,document_id="LAB-FAR")
        self.assertTrue(rows)
        self.assertTrue(all(r["version"]=="2.0" for r in rows))
        self.assertTrue(any("1400" in r["content"] and r["section"].startswith("§2") for r in rows))
        self.assertFalse(keyword_search(self.conn,"1400","FAR","synthetic","public_demo","2026-12-10",5,document_id="LAB-FAR"))

    def test_profile_filter(self):
        public=vector_search(self.conn,self.vector,"ALL","synthetic","public_demo","2027-01-12",20)
        analyst=vector_search(self.conn,self.vector,"ALL","synthetic","analyst","2027-01-12",20)
        self.assertTrue(public)
        self.assertNotIn("LAB-REV",{r["document_id"] for r in public})
        self.assertIn("LAB-REV",{r["document_id"] for r in analyst})
        self.assertEqual(vector_search(self.conn,self.vector,"TEST","synthetic","public_demo","2027-01-12",20),[])

    def test_historical_provenance(self):
        rows=vector_search(self.conn,self.vector,"FAR","historical","analyst",None,3)
        self.assertEqual(len(rows),3)
        self.assertTrue(all(r["document_id"]=="HIST-FAR" and r["source_type"]=="historical"
                            and r["page"]>=1 and r["section"] is None for r in rows))

    def test_cosine_self_similarity(self):
        cid,vec=self.sql("""SELECT e.chunk_id,e.embedding::text FROM chunk_embedding e
            JOIN document_chunk c ON c.id=e.chunk_id JOIN document_version v ON v.id=c.document_version_id
            WHERE e.model_id=%s AND v.document_id='LAB-FAR' AND v.version='2.0' ORDER BY e.chunk_id LIMIT 1""",(MODEL_ID,))[0]
        rows=vector_search(self.conn,np.array(json.loads(vec)),"FAR","synthetic","public_demo","2027-01-12",5,document_id="LAB-FAR")
        self.assertAlmostEqual(rows[0]["score"],1,places=5)
        self.assertIn(cid,{r["chunk_id"] for r in rows if abs(r["score"]-1)<1e-5})


if __name__=="__main__":
    unittest.main(verbosity=2)
