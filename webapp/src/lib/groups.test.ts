import { beforeEach, expect, it, vi } from 'vitest';
import { createGroup, updateGroup, deleteGroup, fetchGroups, readGroup, setMembership } from './groups';
const group = {id: 10, kind:'client', name:'Actual', color:null, icon:null, count:0};
beforeEach(() => vi.stubGlobal('fetch', vi.fn()));
function respond(body: unknown, status=200) { vi.mocked(fetch).mockResolvedValueOnce(new Response(JSON.stringify(body),{status,headers:{'Content-Type':'application/json'}})); }
it('uses real endpoints and preserves explicit null', async () => {
  respond({ok:true,group}); await createGroup({name:'Actual',kind:'client'});
  expect(fetch).toHaveBeenLastCalledWith('/api/webapp/groups',expect.objectContaining({method:'POST',body:JSON.stringify({name:'Actual',kind:'client'})}));
  respond({ok:true,group}); await updateGroup(10,{color:null});
  expect(fetch).toHaveBeenLastCalledWith('/api/webapp/groups/10',expect.objectContaining({method:'PATCH',body:'{"color":null}'}));
  respond({groups:[group]}); expect(await fetchGroups()).toEqual([group]);
  respond({ok:true,deleted:10}); await deleteGroup(10);
});
it('accepts idempotent false results but rejects permission failures', async () => {
  respond({ok:true,domain_id:23,group_id:10,attached:false}); await setMembership(23,10,true);
  respond({ok:true,domain_id:23,group_id:10,detached:false}); await setMembership(23,10,false);
  expect(fetch).toHaveBeenLastCalledWith('/api/webapp/domain/23/groups/10',expect.objectContaining({method:'DELETE'}));
  respond({error:'not found'},404); await expect(setMembership(23,99,true)).rejects.toMatchObject({status:404});
});
it('rejects malformed or partial DTOs', async () => {
  expect(()=>readGroup({...group,count:undefined})).toThrow('invalid_response');
  respond({groups:[{id:10}]}); await expect(fetchGroups()).rejects.toThrow('invalid_response');
});
