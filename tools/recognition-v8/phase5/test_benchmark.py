import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from benchmark import measure, read, sha, write, join_shards


class TestPairing(unittest.TestCase):
    def test_quantity_projection_regression_metric(self):
        ref={"x":3,"y":1}
        base={"x":2,"y":1}
        self.assertEqual(measure({"x":3,"y":1},ref,base)["exact"],1)
        self.assertEqual(measure({"x":3},ref,base)["worse"],1)

    def test_merge_hashes_and_reject_duplicate(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            rows=[dict(alias="a",slice="known"),dict(alias="b",slice="known")]
            write(p/"all",rows)
            for i,r in enumerate(rows):
                write(p/f"m{i}",[r])
                write(p/f"r{i}",dict(manifest_sha256=sha(p/f"m{i}"),results=[r],
                    commit="sha",index_lock_sha256="lock",flags={},numpy="2",opencv="4",cpu_affinity=2,
                    peak_rss_kib=i+10))
            a=Namespace(manifest=p/"all",out=p/"joined",shard=[(p/"m0",p/"r0"),(p/"m1",p/"r1")])
            join_shards(a)
            self.assertEqual(read(a.out)["results"],rows)
            a.shard=[(p/"m0",p/"r0")]*2
            with self.assertRaises(ValueError):
                join_shards(a)


if __name__=="__main__":
    unittest.main()
