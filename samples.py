"""Generate image-only synthetic scans and corresponding mock model fields."""
import os
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path
import pymupdf

def generate(folder, today):
    folder.mkdir(parents=True, exist_ok=True)
    index = {}
    for name in ('invoice','receipt','late','mismatch','uncertain','rescan'):
        invoice = name in ('invoice','rescan')
        day = today - timedelta(days=31 if name=='late' else 0)
        total = 119 if name=='mismatch' else 113
        title = 'INVOICE' if invoice else 'RECEIPT'
        vendor = 'Maple Paper Demo' if invoice else 'Demo Store '+name.title()
        fields = {}
        def field(key, typ, value):
            fields[key] = {typ:value,'confidence':.98}
        field('VendorName' if invoice else 'MerchantName','valueString',vendor)
        field('InvoiceDate' if invoice else 'TransactionDate','valueDate',day.isoformat())
        if invoice:
            field('InvoiceId','valueString','INV-408')
        for key, amount in [('SubTotal' if invoice else 'Subtotal',100),('TotalTax',13),
                            ('InvoiceTotal' if invoice else 'Total',total)]:
            field(key,'valueCurrency',dict(amount=amount,currencyCode='CAD'))
        if name=='uncertain':
            fields['Total']['confidence']=.48
        with pymupdf.open() as doc:
            page = doc.new_page(width=420,height=480)
            lines = [vendor,title,'Invoice # INV-408' if invoice else 'Paid by card',
                     'Date '+day.isoformat(),'Office supplies     CAD 100.00',
                     'Subtotal    CAD 100.00','HST   CAD 13.00',f'Total    CAD {total}.00']
            for i,line in enumerate(lines):
                page.insert_text((34+10*(name=='rescan'),52+i*50),line,fontsize=17)
            raw=page.get_pixmap(dpi=150).tobytes('png')
        (folder/(name+'.png')).write_bytes(raw)
        index[hashlib.sha256(raw).hexdigest()]=[title,fields]
    (folder/'fixtures.json').write_text(json.dumps(index))

if __name__=='__main__':
    generate(Path(os.getenv('LAB_DATA','data'))/'samples',date.today())
