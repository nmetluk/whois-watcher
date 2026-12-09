import { Icon } from './Icon';
import type { Group } from '../lib/groups';
import { groupIcons } from '../lib/groups';
const colors: Record<string, string> = { a0: '#9c4bb5', a1: '#3498db', a2: '#228764', a3: '#af7320', a4: '#c94949', a5: '#6b64bc', a6: '#bd4784', a7: '#54767e' };
export function GroupTag({ group, sm }: { group: Group; sm?: boolean }) {
  const color = colors[group.color || ''] || '#9aa1a8';
  const icon = groupIcons.includes(group.icon as typeof groupIcons[number]) ? group.icon! : 'label';
  return <span className="tg-mini-tag" style={{ background: color + '22', color, fontSize: sm ? 10 : 11 }}><Icon name={icon} style={{ fontSize: 11 }} />{group.name}</span>;
}
