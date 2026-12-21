"""Portable, literal-value exports. No macros or external formulas."""
import csv
import re
from io import BytesIO, StringIO
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape

NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG='http://schemas.openxmlformats.org/package/2006/relationships'
MIME='application/vnd.openxmlformats-officedocument.spreadsheetml.'


def csv_bytes(rows):
    out=StringIO(newline='')
    writer=csv.writer(out,quoting=csv.QUOTE_ALL)
    for row in rows:
        writer.writerow(["'"+x if isinstance(x,str) and re.match(r'^\s*[=+@\-]',x) else x for x in row])
    return out.getvalue().encode('utf-8-sig')


def literal(x):
    return escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]','',str(x))[:32000])


def worksheet(rows):
    cols=''.join(f'<col min="{i}" max="{i}" width="{min(52,max(16,len(name)+4,max(len(str(r[i-1])) for r in rows)+2))}" customWidth="1"/>' for i,name in enumerate(rows[0],1))
    xml=[f'<worksheet xmlns="{NS}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>{cols}</cols><sheetData>']
    for n,row in enumerate(rows,1):
        xml.append(f'<row r="{n}">')
        for i,v in enumerate(row):
            attr=f'r="{chr(65+i)}{n}" s="{1 if n==1 else 0}"'
            if isinstance(v,(float,int)):
                xml.append(f'<c {attr}><v>{v}</v></c>')
            else:
                xml.append(f'<c {attr} t="inlineStr"><is><t xml:space="preserve">{literal(v)}</t></is></c>')
        xml.append('</row>')
    xml.append(f'</sheetData><autoFilter ref="A1:{chr(64+len(rows[0]))}{len(rows)}"/></worksheet>')
    return ''.join(xml)


def workbook(tables):
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        z.writestr('_rels/.rels',f'<Relationships xmlns="{PKG}"><Relationship Id="rId1" Type="{REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        parts={'workbook.xml':'sheet.main','styles.xml':'styles'}
        sheets=''
        links=f'<Relationship Id="style" Type="{REL}/styles" Target="styles.xml"/>'
        for i,(name,rows) in enumerate(tables.items(),1):
            target=f'worksheets/sheet{i}.xml'
            parts[target]='worksheet'
            links+=f'<Relationship Id="rId{i}" Type="{REL}/worksheet" Target="{target}"/>'
            sheets+=f'<sheet name="{literal(name)}" sheetId="{i}" r:id="rId{i}"/>'
            z.writestr('xl/'+target,worksheet(rows))
        types=''.join(f'<Override PartName="/xl/{p}" ContentType="{MIME}{m}+xml"/>' for p,m in parts.items())
        z.writestr('[Content_Types].xml',f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>{types}</Types>')
        z.writestr('xl/_rels/workbook.xml.rels',f'<Relationships xmlns="{PKG}">{links}</Relationships>')
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{NS}" xmlns:r="{REL}"><sheets>{sheets}</sheets></workbook>')
        z.writestr('xl/styles.xml',f'''<styleSheet xmlns="{NS}">
        <fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts>
        <fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF076860"/><bgColor indexed="64"/></patternFill></fill></fills>
        <borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
        <cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/></cellXfs>
        <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>''')
    return out.getvalue()
