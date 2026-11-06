"""Extend trusted 1.12.1 XLSX templates, preserving original data and layout."""
from copy import copy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.worksheet.datavalidation import DataValidation

from procurement_desktop import history
from procurement_legal.imports import HEADERS, ENUM_LABELS

ROOT=Path(__file__).resolve().parents[1]
FIELDS=['medical_category','medical_22f_reason','medical_reason_reference',
        'medical_conditions_recorded','medical_stocking_condition','medical_stocking_reference',
        'medical_emergency_condition','medical_emergency_reference']
FIRST_ATTEMPT = {
    'satin-alma-sablonu.xlsx': '0d26d0e54a26320fc5a4b57affa568b96008fcb42a39e1f00fe5a9a087da6819',
    'satin-alma-sentetik-ornek.xlsx': 'a1d9a216360a567fd6d3fed3f7ce1d6db79b3c72bbcf62925d3c2533a223c6df',
}


def extended(raw):
    workbook=load_workbook(BytesIO(raw));sheet=workbook['Siparisler'];start=sheet.max_column
    for i,name in enumerate(FIELDS,start+1):
        header=sheet.cell(1,i,HEADERS[name]);header._style=copy(sheet.cell(1,start)._style)
        alignment=copy(header.alignment);alignment.wrap_text=True;header.alignment=alignment
        text='İsteğe bağlı alan. Boş alan bilinmiyor kalır; belge veya koşul tahmin edilmez.'
        if name=='medical_conditions_recorded':
            text='Evet: ilaç/aşı/serum/anti-serum/kan/kan ürünü grubunda stoklama ve aciliyet koşullarını ayrı bildir. Diğer22/f kolları bu karşılaştırmayla karara bağlanmaz. Hayır/boş: eski tekil gerekçe akışı; yeni koşul alanlarını boş bırak.'
        elif name=='medical_stocking_condition':
            text='Önerme: ürünün özelliği ve belli sürede kullanılma zorunluluğu nedeniyle stoklanması ekonomik değil. Karşılandığı/Karşılanmadığı/Bilinmiyor bağımsız bildirilir. Acil seçilmesi bunun tersini kanıtlamaz.'
        elif name=='medical_emergency_condition':
            text='Önerme: ürünün acil durumda kullanım gereği var. Diğer koşuldan bağımsız bildirilir. Beyan ve referans varlığı, asıl belgenin içeriği veya hukuki uygunluk doğrulaması değildir.'
        elif name.endswith('_reference'):
            text='İlgili belgenin referansı; hasta bilgisi girmeyin. Yalnız referansın yazılmış olması belgenin gerçekliği/içeriğinin doğrulandığı anlamına gelmez.'
        header.comment=Comment(text,'Satın alma incelemesi')
        for row in range(2,sheet.max_row+1):sheet.cell(row,i)._style=copy(sheet.cell(row,start)._style)
        sheet.column_dimensions[header.column_letter].width=34 if name.endswith('_condition') else 30
        options=list(ENUM_LABELS.get(name,{}).values())
        if name=='medical_conditions_recorded':options=['Evet','Hayır']
        if options:
            formula='"'+','.join(options)+'"'
            if len(formula)>255:raise ValueError('medical_template_dropdown_limit')
            validation=DataValidation(type='list',formula1=formula,allow_blank=True)
            validation.errorTitle='Desteklenen seçenek gerekli';validation.error='Listeden seçin veya bilinmiyorsa boş bırakın.'
            validation.showErrorMessage=True;validation.errorStyle='stop'
            sheet.add_data_validation(validation);validation.add(f'{header.column_letter}2:{header.column_letter}201')
    sheet.row_dimensions[1].height=max(sheet.row_dimensions[1].height or 0,48)
    workbook['Kullanim']['C5']='Kimlikleri metin olarak saklayın. Siparisler ek sütunlarında tıbbi koşullar ayrı bildirilebilir; hasta bilgisi eklemeyin.'
    stream=BytesIO();workbook.save(stream);workbook.close()
    # Canonicalize generated ZIP/core timestamps so reruns have identical bytes.
    result=BytesIO()
    with ZipFile(BytesIO(stream.getvalue())) as source, ZipFile(result,'w',ZIP_DEFLATED,compresslevel=6) as output:
        for name in source.namelist():
            data=source.read(name)
            if name=='docProps/core.xml':
                node=ET.fromstring(data)
                for key in ('created','modified'):
                    stamp=node.find('{http://purl.org/dc/terms/}'+key)
                    if stamp is None:raise ValueError('medical_template_core_date')
                    stamp.text='2026-11-06T00:00:00Z'
                data=ET.tostring(node,encoding='utf8',xml_declaration=True)
            info=ZipInfo(name,date_time=(2026,11,6,0,0,0));info.compress_type=ZIP_DEFLATED
            output.writestr(info,data)
    return result.getvalue()


def apply():
    folder=ROOT/'procurement_legal/templates';result={}
    raw=history.verified_archive((history.CONDITION_INTAKE_LEGACY_ENGINE,history.V6_CORPUS))
    with ZipFile(BytesIO(raw)) as archive:
        baseline=json.loads(archive.read('procurement_legal/templates/registry.json'))
        for kind,entry in baseline.items():
            name=entry['file'];original=archive.read('procurement_legal/templates/'+name)
            if sha256(original).hexdigest()!=entry['sha256']:raise ValueError('medical_template_original_integrity')
            updated=extended(original);path=folder/name
            current=path.read_bytes();checksum=sha256(current).hexdigest()
            if checksum not in (entry['sha256'],sha256(updated).hexdigest(),FIRST_ATTEMPT[name]):
                raise ValueError('medical_template_changed_outside_migration')
            if checksum==FIRST_ATTEMPT[name]:
                saved=ROOT/'output/medical-conditions-v1130-20261106'/('template-first-attempt-'+name)
                if saved.exists() and saved.read_bytes()!=current:raise ValueError('medical_template_first_attempt_changed')
                saved.write_bytes(current)
            if path.read_bytes()!=updated:path.write_bytes(updated)
            result[kind]={'file':name,'sha256':sha256(updated).hexdigest(),'bytes':len(updated)}
    (folder/'registry.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return result


if __name__=='__main__':print(json.dumps(apply(),ensure_ascii=False))
