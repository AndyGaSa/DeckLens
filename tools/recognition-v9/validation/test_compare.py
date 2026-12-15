import unittest
from compare import compare


class BenchmarkGate(unittest.TestCase):
    def cases(self):
        rows=[dict(alias=str(i),slice="frozen",counts={"OP01-001":1}) for i in range(53)]
        base=dict(manifest_sha256="example",index_lock_sha256="a1",opencv="4",numpy="2",cpu_affinity=2,results=rows)
        ref={r["alias"]:{"expected":{"OP01-001":1}} for r in rows}
        return base,ref

    def test_code_loss_veto(self):
        a,ref=self.cases()
        b=dict(a,results=[*a["results"][:-1],dict(a["results"][-1],counts={"OP01-001":2})])
        out,_,_=compare(a,b,ref)
        self.assertEqual(out["individual_code_regressions"],1)
        self.assertEqual(out["exact_losses"],1)
        self.assertFalse(out["passes_minimum"])

    def test_same_split_and_inputs(self):
        a,ref=self.cases()
        out,_,_=compare(a,a,ref)
        self.assertTrue(out["passes_ambition"])
        with self.assertRaises(ValueError):
            compare(a,dict(a,index_lock_sha256="unmatched"),ref)


if __name__=="__main__":
    unittest.main()
