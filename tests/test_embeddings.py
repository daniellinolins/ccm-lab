"""Pure unit tests: no model download or database."""
import sys
from pathlib import Path
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"api"))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from embeddings import DIM, l2, mean_pool, token_windows, vector_literal
from retrieval import filters


class EmbeddingTests(unittest.TestCase):
    def test_pool_excludes_padding(self):
        h=np.zeros((1,3,DIM),np.float32)
        h[0,0,:]=2; h[0,1,:]=4; h[0,2,:]=999
        self.assertTrue(np.allclose(mean_pool(h,np.array([[1,1,0]])),3))

    def test_unit_norm(self):
        self.assertAlmostEqual(float(np.linalg.norm(l2(np.ones(DIM)))),1,places=6)

    def test_vector_dimension_validation(self):
        with self.assertRaises(ValueError):
            vector_literal([1,2])
        with self.assertRaises(ValueError):
            vector_literal(np.zeros(DIM))
        self.assertEqual(len(vector_literal(np.ones(DIM))[1:-1].split(",")),DIM)

    def test_windows_preserve_all_content(self):
        content=list(range(50,1500))
        prefix=[8,9]
        windows=token_windows(content,prefix,0,2)
        self.assertTrue(all(len(w)<=512 and w[:3]==[0,8,9] and w[-1]==2 for w in windows))
        self.assertEqual([x for w in windows for x in w[3:-1]],content)

    def test_public_filters(self):
        _,p=filters("FAR","synthetic","public_demo","2027-01-12",True)
        self.assertEqual(p,["synthetic",["FAR","ALL"],["public_demo"],"2027-01-12","2027-01-12"])

    def test_historical_restriction(self):
        with self.assertRaises(ValueError):
            filters("FAR","historical","public_demo",None)
        with self.assertRaises(ValueError):
            filters("FAR","historical","analyst","2027-01-12")
        with self.assertRaises(ValueError):
            filters("FAR","synthetic","analyst",None)


if __name__=="__main__":
    unittest.main(verbosity=2)
