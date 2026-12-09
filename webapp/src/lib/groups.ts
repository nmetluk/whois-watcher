import { api } from './api';
export type Group = { id: number; kind: 'client' | 'personal'; name: string; color: string | null; icon: string | null; count: number };
export type GroupPatch = { name?: string; color?: string | null; icon?: string | null };
export const groupIcons = ['label', 'folder_special', 'corporate_fare', 'public', 'language', 'shield'] as const;
export const groupColors = ['a0', 'a1', 'a2', 'a3', 'a4', 'a5', 'a6', 'a7'];
export function readGroup(value: unknown): Group {
  const g = value as Group;
  if (!g || !Number.isSafeInteger(g.id) || g.id <= 0 || !['client', 'personal'].includes(g.kind)
      || typeof g.name !== 'string' || (g.color !== null && typeof g.color !== 'string')
      || (g.icon !== null && typeof g.icon !== 'string') || !Number.isInteger(g.count) || g.count < 0) throw new Error('invalid_response');
  return g;
}
export async function fetchGroups(): Promise<Group[]> {
  const result = await api.get('/groups');
  if (!Array.isArray(result?.groups)) throw new Error('invalid_response');
  return result.groups.map(readGroup);
}
export async function createGroup(patch: GroupPatch & { name: string; kind: Group['kind'] }) { return readGroup((await api.post('/groups', patch)).group); }
export async function updateGroup(id: number, patch: GroupPatch) { return readGroup((await api.patch(`/groups/${id}`, patch)).group); }
export async function deleteGroup(id: number) { const result = await api.del(`/groups/${id}`); if (result?.ok !== true || result.deleted !== id) throw new Error('invalid_response'); }
export async function setMembership(did: number, gid: number, enabled: boolean) {
  const result = enabled ? await api.post(`/domain/${did}/groups`, { group_id: gid }) : await api.del(`/domain/${did}/groups/${gid}`);
  if (result?.ok !== true || result.domain_id !== did || result.group_id !== gid || typeof result[enabled ? 'attached' : 'detached'] !== 'boolean') throw new Error('invalid_response');
}
