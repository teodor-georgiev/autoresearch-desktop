"""Portable Word OOXML export: editable text, styled headings, embedded figures."""
import io,zipfile,re
from xml.sax.saxutils import escape,quoteattr
from paper_export import blocks,plot_png,equation_png,atomic_output
W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P="http://schemas.openxmlformats.org/package/2006/relationships"
def clean(s):return escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]","",str(s)))
def para(s,style="Normal"):
 return '<w:p><w:pPr><w:pStyle w:val="'+style+'"/></w:pPr><w:r><w:t xml:space="preserve">'+clean(s)+'</w:t></w:r></w:p>'
def word_export(path,p,formulas,graphs):
 body=[para(p["title"],"Title"),para(p["authors"],"Subtitle"),para("Abstract","Heading1")]
 body.extend(para(line) for line in p["abstract"].splitlines())
 for kind,line in blocks(p):
  if kind!="space":body.append(para(line,{"heading":"Heading1","subheading":"Heading2"}.get(kind,"Normal")))
 media=[]
 def picture(data,name):
  from PIL import Image
  with Image.open(io.BytesIO(data)) as im:
   width,height=im.size
  ratio=min(5500000/width,4200000/height)
  cx,cy=int(width*ratio),int(height*ratio)
  i=len(media)+1;media.append(data)
  alt=quoteattr(re.sub(r"[\x00-\x1f]","",name)[:150])
  return f'<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{i}" name="Figure {i}" descr={alt}/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="{i}" name="Figure {i}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="rId{i+1}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
 if formulas:
  body.append(para("Equations","Heading1"))
  for f in formulas:
   body.append(para(f["name"],"Heading2"));body.append(picture(equation_png(f["latex"]),f["name"]));body.append(para("LaTeX source: "+f["latex"],"Caption"))
 if graphs:
  body.append(para("Figures","Heading1"))
  for g in graphs:
   body.append(para(g["name"],"Heading2"));body.append(picture(plot_png(g),g["name"]))
 if p["references"].strip():
  body.append(para("References","Heading1"));body.extend(para(l) for l in p["references"].splitlines() if l.strip())
 body.append('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>')
 doc=f'<w:document xmlns:w="{W}" xmlns:r="{R}" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><w:body>'+''.join(body)+'</w:body></w:document>'
 def style(id,name,size,bold=False,level=None):
  ppr='<w:pPr><w:spacing w:before="240" w:after="120"/>'+ (f'<w:keepNext/><w:outlineLvl w:val="{level}"/>' if level is not None else '')+'</w:pPr>'
  return f'<w:style w:type="paragraph" w:styleId="{id}"><w:name w:val="{name}"/><w:basedOn w:val="Normal"/>{ppr}<w:rPr>'+('<w:b/>' if bold else '')+f'<w:sz w:val="{size}"/></w:rPr></w:style>'
 styles=f'<w:styles xmlns:w="{W}"><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:pPr><w:spacing w:after="160" w:line="360" w:lineRule="auto"/></w:pPr><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="24"/></w:rPr></w:style>'+style("Title","Title",40,True)+style("Subtitle","Subtitle",26)+style("Heading1","heading 1",30,True,0)+style("Heading2","heading 2",26,True,1)+style("Caption","Caption",20)+'</w:styles>'
 ct='<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>'
 root=f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>'
 rels=f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/styles" Target="styles.xml"/>'+''.join(f'<Relationship Id="rId{i+2}" Type="{R}/image" Target="media/image{i+1}.png"/>' for i in range(len(media)))+'</Relationships>'
 def write(tmp):
  with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as z:
   for name,data in {"[Content_Types].xml":ct,"_rels/.rels":root,"word/document.xml":doc,"word/styles.xml":styles,"word/_rels/document.xml.rels":rels}.items():z.writestr(name,'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'+data)
   for i,data in enumerate(media,1):z.writestr(f"word/media/image{i}.png",data)
 atomic_output(path,write)
