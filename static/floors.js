// floors.js - who works where. The 3D office, the elevator, the 2D badges and Team all read this one table.
// Move a helper by moving its id. A floor is only a place: it never gives anyone rights.
export const FLOORS = [
  { n: 6, name: 'Leadership', color: '#d99a4e', wall: 0xc98d4a, trim: 0x8a5a2b, agents: ['planner', 'director'],
    spots: [{ id: '@plan', label: 'Open the plan', kind: 'roadmap' }, { id: '@team', label: 'Open Team', kind: 'conference' }] },
  { n: 5, name: 'Economy', color: '#e0a21a', wall: 0xe0a838, trim: 0x9a6b12, agents: ['economy', 'gamepass'],
    spots: [{ id: 'economy', label: 'Ask about prices', kind: 'prices' }] },
  { n: 4, name: 'Quality', color: '#9b7be8', wall: 0x9a80dc, trim: 0x5d4699, agents: ['critic', 'bugtester', 'playtester', 'security'],
    spots: [{ id: '@tasks', label: 'See failed checks', kind: 'bench' }, { id: '@reviews', label: 'Open reviews', kind: 'screen' }] },
  { n: 3, name: 'Creative', color: '#ef7f73', wall: 0xf08d80, trim: 0xa94a40, agents: ['artist', 'vfx', 'sound', 'cinematic'],
    spots: [{ id: '@reviews', label: 'See the newest preview', kind: 'stage' }] },
  { n: 2, name: 'Engineering', color: '#3f7fe8', wall: 0x3f78d8, trim: 0x1f4590, agents: ['modeler', 'scripter', 'ui'],
    spots: [{ id: 'modeler', label: 'Look at the model table', kind: 'table' }] },
  { n: 1, name: 'Lobby and research', color: '#2aa394', wall: 0x3bab9c, trim: 0x17695f, agents: ['scout', 'librarian'],
    spots: [{ id: '@directory', label: 'Ask reception: find someone', kind: 'reception' }, { id: '@library', label: 'Open the Knowledge Library', kind: 'books' }] },
];
/** the floor of a helper. A new helper nobody placed yet gets a desk in the lobby, so nobody is ever missing */
export const floorOf = id => FLOORS.find(f => f.agents.includes(id)) || FLOORS.find(f => f.n === 1);
export const floorAt = n => FLOORS.find(f => f.n === n) || null;
export const staffOf = (f, all) => [...f.agents.filter(id => all.includes(id)), ...(f.n === 1 ? all.filter(id => !FLOORS.some(x => x.agents.includes(id))) : [])];
