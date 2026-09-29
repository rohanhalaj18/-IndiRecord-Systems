import sys
sys.path.insert(0, 'backend')
from app.services.gemini.gemini_client import _mock_gemini_extraction, call_gemini
import asyncio

ocr_result = {
    'document_id': 'test',
    'pages': [{'page_number':1,'blocks':[
        {'block_id':'block_1_0','text':'Survey No: 123/4A','bbox':[10,20,100,40],'confidence':0.95},
        {'block_id':'block_1_1','text':'Owner: Ramesh Kumar','bbox':[10,50,140,70],'confidence':0.92},
        {'block_id':'block_1_2','text':'Village: Rampur','bbox':[10,80,120,100],'confidence':0.88},
        {'block_id':'block_1_3','text':'Area: 2.50 acres','bbox':[10,110,130,130],'confidence':0.90},
        {'block_id':'block_1_4','text':'RTC Record','bbox':[10,140,100,160],'confidence':0.85},
    ]}],
    'concatenated_text':'Survey No: 123/4A\nOwner: Ramesh Kumar\nVillage: Rampur\nArea: 2.50 acres\nRTC Record',
    'total_blocks':5,
    'page_count':1,
    'all_boxes': []
}
ocr_result['all_boxes']=[{'block_id':b['block_id'],'text':b['text'],'bbox':b['bbox'],'confidence':b['confidence'],'page':1} for b in ocr_result['pages'][0]['blocks']]

res = _mock_gemini_extraction(ocr_result)
print('mock doc_type', res['document_type'])
print('fields:')
for f in res['fields'][:8]:
    print(f"  {f['name']:22s} value={str(f['value']):18s} status={f['status']:10s} evidence={str(f['evidence'])[:22]:22s} blocks={f['source_block_ids']}")
khata = next((x for x in res['fields'] if x['name']=='khata_number'), None)
print('khata should be null:', khata)
print('warnings', res['warnings'])

async def test_call():
    r = await call_gemini(ocr_result)
    print('call_gemini ok type', r['document_type'])

asyncio.run(test_call())

# Anti-hallucination: no khata in OCR → null, not invented
assert khata is not None and khata['value'] is None, 'anti-hallucination failed: khata should be null'
# Survey should be extracted
surv = next((x for x in res['fields'] if x['name']=='survey_number'), None)
assert surv and surv['value'] is not None, 'survey should be extracted'
print('ALL ASSERTS PASSED')
