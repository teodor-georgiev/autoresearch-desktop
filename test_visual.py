import unittest
from ui_icons import ICONS, icon_image
class Icons(unittest.TestCase):
 def test_icons(self):
  self.assertGreaterEqual(len(ICONS),10)
  for name in ICONS:
   im=icon_image(name)
   self.assertEqual(im.size,(18,18))
   self.assertGreater(im.getbbox()[2],0)
if __name__=="__main__":unittest.main()
