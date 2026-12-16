import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import catalog_sync as sync
import vision

PAGE = b'<option value="123456">Starter [ST-39]</option>'
CARD = b"""<dl class="modalCol" id="ST39-001">
<div class="infoCol"><span>ST39-001</span><span>C</span><span>EVENT</span></div>
<div class="cardName">Test</div><div><h3>Color</h3>Green</div>
<img src="/images/cardlist/card/ST39-001.png"></dl>"""


class CatalogUpdates(unittest.TestCase):
    def test_discovery(self):
        self.assertEqual(sync.series(PAGE.decode().replace('ST-39','OP-19')), {'123456':'OP19'})
        with self.assertRaises(ValueError):
            sync.parse(CARD.decode().replace('ST39-001','../ST39-001'),'ST39')
        with self.assertRaises(ValueError):
            sync.parse(CARD.decode(),'OP19')

    def test_retry_and_hot_reload(self):
        stop = Mock()
        stop.wait.return_value = stop.is_set.return_value = False
        pixels = sync.np.random.default_rng(42).integers(0,256,(560,400,3),dtype='uint8')
        png = sync.cv.imencode('.png', pixels)[1].tobytes()
        vision._active_catalog.cache_clear()
        self.addCleanup(vision._active_catalog.cache_clear)
        with tempfile.TemporaryDirectory() as tmp, patch.object(sync,'ROOT',Path(tmp)), \
                patch.object(vision,'base_catalog',return_value={}), \
                patch.object(vision.supplemental,'entries',return_value={}), \
                patch.object(sync,'fetch',side_effect=[PAGE,CARD,b'bad',png]) as fetch:
            sync.run_once(stop)
            self.assertEqual(sync.status()['pending'],1)
            self.assertNotIn('ST39-001',vision.catalog())
            sync.run_once(stop)
            self.assertEqual(vision.catalog()['ST39-001']['name'],'Test')
            self.assertTrue((Path(tmp)/'ST39-001.npz').exists())
            sync.run_once(stop)
            self.assertEqual(fetch.call_count,4)
            self.assertEqual(sync.status()['pending'],0)
