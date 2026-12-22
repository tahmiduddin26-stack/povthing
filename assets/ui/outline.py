"""Crops a rendered icon to 256 px and draws the dark outline of the UI kit. py -3 outline.py <png>..."""
import sys
from PIL import Image,ImageFilter
for p in sys.argv[1:]:
    im=Image.open(p).convert("RGBA"); im=im.crop(im.getchannel("A").getbbox())
    k=236/max(im.size); im=im.resize((int(im.width*k),int(im.height*k)),Image.LANCZOS)
    c=Image.new("RGBA",(256,256)); c.paste(im,((256-im.width)//2,(256-im.height)//2))
    o=c.getchannel("A").filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1))
    bg=Image.new("RGBA",c.size,(12,14,34,0)); bg.putalpha(o); bg.alpha_composite(c); bg.save(p)
