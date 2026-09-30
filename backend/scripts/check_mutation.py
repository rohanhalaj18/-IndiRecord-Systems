import sys
sys.path.insert(0, 'backend')
from app.services.gemini.gemini_client import _mock_gemini_extraction

ocr = {'document_id':'x','pages':[{'page_number':1,'blocks':[{'block_id':'b1','text':'Survey No: 123/4A','bbox':[0,0,10,10],'confidence':0.9}]}],'concatenated_text':'Survey No: 123/4A','total_blocks':1,'page_count':1,'all_boxes':[{'block_id':'b1','text':'Survey No: 123/4A','bbox':[0,0,10,10],'confidence':0.9,'page':1}]}
r = _mock_gemini_extraction(ocr)
for f in r['fields']:
    print(f['name'], repr(f['value']), f['status'])
    assert (f['value'] is None) == (f['status']=='MISSING'), f"status mismatch for {f['name']}"
print('missing fields correctly null')

ocr2 = {'document_id':'x','pages':[{'page_number':1,'blocks':[
    {'block_id':'b1','text':'Mutation No: MR-2023-00123','bbox':[0,0,10,10],'confidence':0.9},
    {'block_id':'b2','text':'Village: Rampur','bbox':[0,0,10,10],'confidence':0.9},
    {'block_id':'b3','text':'Mutation Document','bbox':[0,0,10,10],'confidence':0.8}
]}],'concatenated_text':'Mutation No: MR-2023-00123\nVillage: Rampur\nMutation Document','total_blocks':3,'page_count':1,
'all_boxes':[{'block_id':'b1','text':'Mutation No: MR-2023-00123','bbox':[0,0,10,10],'confidence':0.9,'page':1},{'block_id':'b2','text':'Village: Rampur','bbox':[0,0,10,10],'confidence':0.9,'page':1}]}
r2 = _mock_gemini_extraction(ocr2)
print('mutation type', r2['document_type'])
mut = next(f for f in r2['fields'] if f['name']=='mutation_number')
print('mutation_number', mut)
assert mut['value'] is not None
print('mutation test passed')
