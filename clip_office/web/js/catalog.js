// Furniture catalog + the default office layout. All models are CC0 from Kenney (kenney.nl).
// Every model faces +Z. Positions are metres. rot is radians around Y.
const F = n => 'furniture/' + n;

// anchors: places people use. kind = sit | stand | work | coffee | watch | pet ; local [x, z]; face = yaw (radians, 0 = +Z)
export const CATALOG = {
  // ---------- staff / special (built by code from several models) ----------
  workdesk: { label: 'Staff desk', cat: 'Staff', foot: [1.5, 1.0], special: true, thumb: 'desk',
    anchors: [{ kind: 'work', at: [0, 0.95], face: Math.PI }, { kind: 'visit', at: [1.05, 0.7], face: -Math.PI / 2 }] },
  managerDesk: { label: 'Manager desk', cat: 'Staff', foot: [2.0, 2.3], special: true, thumb: 'deskCorner',
    anchors: [{ kind: 'work', at: [0.2, 0.95], face: Math.PI }, { kind: 'visit', at: [1.3, 0.9], face: -Math.PI / 2 }] },
  receptionDesk: { label: 'Reception desk', cat: 'Staff', foot: [3.0, 1.0], special: true, thumb: 'kitchenBar',
    anchors: [{ kind: 'work', at: [0, -0.95], face: 0, h: 0.44 }, { kind: 'visit', at: [0, 1.1], face: Math.PI }] },
  coffeeStation: { label: 'Coffee station', cat: 'Kitchen', foot: [1.9, 0.9], special: true, thumb: 'kitchenCoffeeMachine',
    anchors: [{ kind: 'coffee', at: [-0.45, 0.95], face: Math.PI }, { kind: 'coffee', at: [0.45, 0.95], face: Math.PI }] },
  waterCooler: { label: 'Water cooler', cat: 'Kitchen', foot: [0.5, 0.5], special: true, thumb: 'kitchenFridgeSmall',
    anchors: [{ kind: 'drink', at: [0, 0.75], face: Math.PI }] },
  whiteboard: { label: 'Whiteboard', cat: 'Special', foot: [3.4, 0.3], special: true, thumb: 'paneling', wall: true,
    anchors: [{ kind: 'look', at: [0, 1.2], face: Math.PI }] },
  cinemaScreen: { label: 'Cinema screen', cat: 'Special', foot: [7.6, 0.3], special: true, thumb: 'televisionModern', wall: true,
    anchors: [{ kind: 'present', at: [-4.4, 1.6], face: Math.PI * 0.85 }] },
  cinemaSeat: { label: 'Cinema seat', cat: 'Special', model: F('loungeChair'), scale: 2.0, tint: 0xB3262E, thumb: 'loungeChair',
    anchors: [{ kind: 'cinema', at: [0, 0.05], face: 0, h: 0.36 }] },
  galleryBoard: { label: 'Clip gallery board', cat: 'Special', foot: [3.2, 0.4], special: true, thumb: 'paneling',
    anchors: [{ kind: 'look', at: [0, 1.4], face: Math.PI }] },
  displayScreen: { label: 'Clip display', cat: 'Special', foot: [1.2, 0.6], special: true, thumb: 'televisionModern',
    anchors: [{ kind: 'look', at: [0, 1.3], face: Math.PI }] },
  dogBed: { label: 'Dog bed', cat: 'Special', foot: [1.0, 0.8], special: true, thumb: 'pillowBlue', anchors: [{ kind: 'dogbed', at: [0, 0], face: 0 }] },
  dogBowl: { label: 'Dog bowl', cat: 'Special', foot: [0.4, 0.4], special: true, thumb: 'pillow', block: false, anchors: [{ kind: 'dogbowl', at: [0, 0.45], face: Math.PI }] },
  inboxPile: { label: 'Inbox pile', cat: 'Special', foot: [0.8, 0.6], special: true, thumb: 'cardboardBoxClosed', block: false },
  neonSign: { label: 'Neon sign', cat: 'Special', foot: [4.0, 0.2], special: true, thumb: 'lampWall', wall: true, block: false },
  // ---------- seating ----------
  chairDesk: { label: 'Office chair', cat: 'Seating', model: F('chairDesk'), anchors: [{ kind: 'sit', at: [0, 0], face: 0, h: 0.44 }] },
  chair: { label: 'Chair', cat: 'Seating', model: F('chair'), anchors: [{ kind: 'sit', at: [0, 0], face: 0 }] },
  chairCushion: { label: 'Cushion chair', cat: 'Seating', model: F('chairCushion'), anchors: [{ kind: 'sit', at: [0, 0], face: 0 }] },
  chairModernCushion: { label: 'Modern chair', cat: 'Seating', model: F('chairModernCushion'), anchors: [{ kind: 'sit', at: [0, 0], face: 0 }] },
  chairRounded: { label: 'Round chair', cat: 'Seating', model: F('chairRounded'), anchors: [{ kind: 'sit', at: [0, 0], face: 0 }] },
  loungeChair: { label: 'Armchair', cat: 'Seating', model: F('loungeChair'), anchors: [{ kind: 'sit', at: [0, 0.05], face: 0, h: 0.36 }] },
  loungeChairRelax: { label: 'Relax chair', cat: 'Seating', model: F('loungeChairRelax'), anchors: [{ kind: 'sit', at: [0, 0.1], face: 0, h: 0.36 }] },
  loungeDesignChair: { label: 'Design chair', cat: 'Seating', model: F('loungeDesignChair'), anchors: [{ kind: 'sit', at: [0, 0.05], face: 0, h: 0.33 }] },
  loungeSofa: { label: 'Sofa', cat: 'Seating', model: F('loungeSofa'), anchors: [{ kind: 'sit', at: [-0.45, 0.05], face: 0, h: 0.36 }, { kind: 'sit', at: [0.45, 0.05], face: 0, h: 0.36 }] },
  loungeDesignSofa: { label: 'Design sofa', cat: 'Seating', model: F('loungeDesignSofa'), anchors: [{ kind: 'sit', at: [-0.7, 0.05], face: 0, h: 0.33 }, { kind: 'sit', at: [0, 0.05], face: 0, h: 0.33 }, { kind: 'sit', at: [0.7, 0.05], face: 0, h: 0.33 }] },
  loungeSofaLong: { label: 'Long sofa', cat: 'Seating', model: F('loungeSofaLong'), anchors: [{ kind: 'sit', at: [0, 0.05], face: 0, h: 0.36 }] },
  loungeSofaCorner: { label: 'Corner sofa', cat: 'Seating', model: F('loungeSofaCorner') },
  loungeDesignSofaCorner: { label: 'Corner design sofa', cat: 'Seating', model: F('loungeDesignSofaCorner') },
  loungeSofaOttoman: { label: 'Ottoman', cat: 'Seating', model: F('loungeSofaOttoman') },
  bench: { label: 'Bench', cat: 'Seating', model: F('bench') },
  benchCushion: { label: 'Cushion bench', cat: 'Seating', model: F('benchCushion') },
  stoolBar: { label: 'Bar stool', cat: 'Seating', model: F('stoolBar'), anchors: [{ kind: 'sit', at: [0, 0], face: 0, h: 0.62 }] },
  stoolBarSquare: { label: 'Square stool', cat: 'Seating', model: F('stoolBarSquare') },
  // ---------- tables ----------
  desk: { label: 'Desk', cat: 'Tables', model: F('desk') },
  deskCorner: { label: 'Corner desk', cat: 'Tables', model: F('deskCorner') },
  table: { label: 'Table', cat: 'Tables', model: F('table'), anchors: [{ kind: 'chat', at: [0, 0.75], face: Math.PI }, { kind: 'chat', at: [0, -0.75], face: 0 }] },
  tableGlass: { label: 'Glass table', cat: 'Tables', model: F('tableGlass') },
  tableCloth: { label: 'Table with cloth', cat: 'Tables', model: F('tableCloth') },
  tableRound: { label: 'Round table', cat: 'Tables', model: F('tableRound'), anchors: [{ kind: 'chat', at: [0.95, 0], face: -Math.PI / 2 }, { kind: 'chat', at: [-0.95, 0], face: Math.PI / 2 }, { kind: 'chat', at: [0, 1.0], face: Math.PI }] },
  tableCoffee: { label: 'Coffee table', cat: 'Tables', model: F('tableCoffee') },
  tableCoffeeGlass: { label: 'Glass coffee table', cat: 'Tables', model: F('tableCoffeeGlass') },
  tableCoffeeSquare: { label: 'Square coffee table', cat: 'Tables', model: F('tableCoffeeSquare') },
  sideTable: { label: 'Side table', cat: 'Tables', model: F('sideTable') },
  sideTableDrawers: { label: 'Drawer table', cat: 'Tables', model: F('sideTableDrawers') },
  tableCross: { label: 'Big table', cat: 'Tables', model: F('tableCross'), scale: 1.6 },
  // ---------- storage ----------
  bookcaseOpen: { label: 'Bookcase', cat: 'Storage', model: F('bookcaseOpen') },
  bookcaseClosed: { label: 'Closed bookcase', cat: 'Storage', model: F('bookcaseClosed') },
  bookcaseClosedWide: { label: 'Wide bookcase', cat: 'Storage', model: F('bookcaseClosedWide') },
  bookcaseClosedDoors: { label: 'Cabinet', cat: 'Storage', model: F('bookcaseClosedDoors') },
  bookcaseOpenLow: { label: 'Low shelf', cat: 'Storage', model: F('bookcaseOpenLow') },
  cabinetTelevision: { label: 'TV cabinet', cat: 'Storage', model: F('cabinetTelevision') },
  cardboardBoxClosed: { label: 'Box', cat: 'Storage', model: F('cardboardBoxClosed') },
  cardboardBoxOpen: { label: 'Open box', cat: 'Storage', model: F('cardboardBoxOpen') },
  coatRackStanding: { label: 'Coat rack', cat: 'Storage', model: F('coatRackStanding') },
  // ---------- decor ----------
  rugRectangle: { label: 'Rug', cat: 'Decor', model: F('rugRectangle'), scale: 2.4, block: false },
  rugRound: { label: 'Round rug', cat: 'Decor', model: F('rugRound'), scale: 2.6, block: false },
  rugRounded: { label: 'Rounded rug', cat: 'Decor', model: F('rugRounded'), scale: 2.4, block: false },
  rugSquare: { label: 'Square rug', cat: 'Decor', model: F('rugSquare'), scale: 2.4, block: false },
  rugDoormat: { label: 'Doormat', cat: 'Decor', model: F('rugDoormat'), scale: 2.4, block: false },
  bear: { label: 'Teddy bear', cat: 'Decor', model: F('bear'), scale: 1.2 },
  books: { label: 'Books', cat: 'Decor', model: F('books') },
  radio: { label: 'Radio', cat: 'Decor', model: F('radio') },
  trashcan: { label: 'Trash can', cat: 'Decor', model: F('trashcan') },
  pillow: { label: 'Pillow', cat: 'Decor', model: F('pillow'), block: false },
  pillowBlue: { label: 'Blue pillow', cat: 'Decor', model: F('pillowBlue'), block: false },
  // ---------- plants & lights ----------
  pottedPlant: { label: 'Big plant', cat: 'Plants', model: F('pottedPlant'), scale: 1.7 },
  plantSmall1: { label: 'Small plant', cat: 'Plants', model: F('plantSmall1'), scale: 2.2 },
  plantSmall2: { label: 'Small plant 2', cat: 'Plants', model: F('plantSmall2'), scale: 2.2 },
  plantSmall3: { label: 'Small plant 3', cat: 'Plants', model: F('plantSmall3'), scale: 2.2 },
  lampRoundFloor: { label: 'Floor lamp', cat: 'Lights', model: F('lampRoundFloor'), light: 1.75 },
  lampSquareFloor: { label: 'Square floor lamp', cat: 'Lights', model: F('lampSquareFloor'), light: 1.75 },
  lampRoundTable: { label: 'Table lamp', cat: 'Lights', model: F('lampRoundTable') },
  lampSquareTable: { label: 'Square table lamp', cat: 'Lights', model: F('lampSquareTable') },
  // ---------- electronics & kitchen ----------
  televisionModern: { label: 'TV', cat: 'Electronics', model: F('televisionModern') },
  televisionVintage: { label: 'Retro TV', cat: 'Electronics', model: F('televisionVintage') },
  laptop: { label: 'Laptop', cat: 'Electronics', model: F('laptop') },
  speaker: { label: 'Speaker', cat: 'Electronics', model: F('speaker') },
  speakerSmall: { label: 'Small speaker', cat: 'Electronics', model: F('speakerSmall') },
  computerScreen: { label: 'Monitor', cat: 'Electronics', model: F('computerScreen') },
  kitchenFridge: { label: 'Fridge', cat: 'Kitchen', model: F('kitchenFridge') },
  kitchenFridgeLarge: { label: 'Big fridge', cat: 'Kitchen', model: F('kitchenFridgeLarge') },
  kitchenCabinet: { label: 'Kitchen cabinet', cat: 'Kitchen', model: F('kitchenCabinet') },
  kitchenBar: { label: 'Kitchen bar', cat: 'Kitchen', model: F('kitchenBar') },
  kitchenMicrowave: { label: 'Microwave', cat: 'Kitchen', model: F('kitchenMicrowave') },
  kitchenSink: { label: 'Sink', cat: 'Kitchen', model: F('kitchenSink') },
  toaster: { label: 'Toaster', cat: 'Kitchen', model: F('toaster') },
};
export const CATS = ['Staff', 'Seating', 'Tables', 'Storage', 'Decor', 'Plants', 'Lights', 'Electronics', 'Kitchen', 'Special'];

const P = Math.PI;
let n = 0;
const it = (type, x, z, rot = 0, extra = {}) => ({ id: 'i' + (++n), type, x, z, rot, ...extra });
const wall = (x1, z1, x2, z2, kind = 'glass') => ({ id: 'w' + (++n), x1, z1, x2, z2, kind });

export function defaultLayout() {
  n = 0;
  return {
    version: 2,
    floor: { x0: -18, x1: 18, z0: -13, z1: 13 },
    zones: [
      { name: 'WORK AREA', x0: -18, x1: 3, z0: -13, z1: 1, floor: 'wood' },
      { name: 'THEATER', x0: 3, x1: 18, z0: -13, z1: -1, floor: 'cinema' },
      { name: 'OUTPUTS', x0: 3, x1: 18, z0: -1, z1: 13, floor: 'tiles' },
      { name: 'RECEPTION', x0: -18, x1: -6, z0: 1, z1: 13, floor: 'marble' },
      { name: 'LOUNGE', x0: -6, x1: 3, z0: 1, z1: 13, floor: 'wood2' },
    ],
    walls: [
      wall(-18, -13, 3, -13, 'window'), wall(3, -13, 18, -13, 'solid'), wall(-18, -13, -18, 13, 'solid'),
      // work | reception & lounge
      wall(-18, 1, -13, 1), wall(-11, 1, -3, 1), wall(-1, 1, 3, 1),
      // reception | lounge
      wall(-6, 1, -6, 5.5), wall(-6, 7.5, -6, 13),
      // work | theater, work | outputs, lounge | outputs
      wall(3, -13, 3, -7, 'smoked'), wall(3, -5, 3, -1, 'smoked'), wall(3, -1, 3, 1), wall(3, 1, 3, 5), wall(3, 7, 3, 13),
      // theater | outputs
      wall(3, -1, 9, -1, 'smoked'), wall(11, -1, 18, -1, 'smoked'),
    ],
    items: [
      // ---- work area
      it('workdesk', -15, -9.2, 0, { owner: 'transcriber' }), it('workdesk', -11.6, -9.2, 0, { owner: 'scout' }),
      it('workdesk', -8.2, -9.2, 0, { owner: 'fx' }), it('workdesk', -4.8, -9.2, 0, { owner: 'voice' }),
      it('workdesk', -15, -4.2, 0, { owner: 'editor' }), it('workdesk', -11.6, -4.2, 0, { owner: 'qa' }),
      it('managerDesk', -0.6, -9.8, 0, { owner: 'manager' }),
      it('whiteboard', -17.8, -6.5, P / 2), it('waterCooler', 2.3, -12.4, 0),
      it('pottedPlant', -17.2, -12.3), it('pottedPlant', 2.2, 0.2), it('bookcaseOpen', -6.5, -12.6), it('bookcaseClosedWide', -2.6, -12.6),
      it('plantSmall2', -8.2, -4.6), it('rugRectangle', -6.6, -4.1, 0), it('loungeChair', -5.6, -3.4, -P / 2.5), it('tableCoffee', -6.8, -4.2),
      it('lampRoundFloor', -17.3, -1.5), it('trashcan', -9.8, -12.6),
      // ---- theater
      it('cinemaScreen', 10.5, -12.75, 0), it('speaker', 5.6, -12.4), it('speaker', 15.4, -12.4),
      ...[-7.4, -5.4, -3.4].flatMap((z, r) => [6.8, 8.6, 10.4, 12.2, 14.0].map(x => it('cinemaSeat', x + (r % 2) * 0.3, z, P))),
      it('workdesk', 16.3, -3.0, 0, { owner: 'theater' }), it('plantSmall1', 4.0, -1.8), it('lampSquareFloor', 17.4, -12.2),
      // ---- outputs
      it('galleryBoard', 6.2, -0.45, 0), it('galleryBoard', 10.0, -0.45, 0), it('galleryBoard', 13.8, -0.45, 0),
      it('workdesk', 6.5, 4.6, 0, { owner: 'copy' }), it('workdesk', 10.0, 4.6, 0, { owner: 'seo' }),
      it('displayScreen', 14.2, 8.2, 0), it('displayScreen', 16.4, 8.2, 0), it('bookcaseOpen', 17.4, 2.0, -P / 2),
      it('rugRound', 8.2, 9.5), it('loungeDesignSofa', 8.2, 11.4, P), it('tableCoffeeGlass', 8.2, 9.6), it('pottedPlant', 17.3, 12.3), it('bear', 17.3, 4.0, -P / 2),
      // ---- reception
      it('receptionDesk', -12, 6.4, 0, { owner: 'reception' }), it('inboxPile', -13.0, 6.4, 0), it('neonSign', -12, 1.15, 0),
      it('loungeSofa', -17.2, 9.8, P / 2), it('loungeSofa', -17.2, 11.8, P / 2), it('tableCoffeeSquare', -16.2, 10.8),
      it('rugDoormat', -12, 12.6), it('coatRackStanding', -7.0, 12.2), it('pottedPlant', -17.3, 2.0), it('plantSmall3', -7.0, 2.0),
      // ---- lounge
      it('coffeeStation', -3.8, 1.75, 0), it('kitchenFridge', -1.9, 1.7, 0), it('tableRound', -1.5, 6.6), it('stoolBar', -2.5, 6.6, P / 2), it('stoolBar', -0.5, 6.6, -P / 2),
      it('loungeDesignSofa', -2.0, 11.6, P), it('rugRounded', -2.0, 10.0), it('tableCoffee', -2.0, 9.9), it('dogBed', 1.6, 3.2), it('dogBowl', 2.3, 4.5),
      it('plantSmall1', 2.4, 12.4), it('lampRoundFloor', -5.4, 12.4),
    ],
  };
}

// people looks (Kenney Mini Characters)
export const STAFF_MODELS = {
  reception: 'character-female-f', manager: 'character-female-a', transcriber: 'character-female-b', scout: 'character-male-a',
  fx: 'character-female-c', voice: 'character-male-b', editor: 'character-male-c', qa: 'character-female-d', copy: 'character-male-d',
  seo: 'character-female-e', theater: 'character-male-e',
};
export const AUDIENCE = [
  ['a1', 'Jay', 'character-male-f'], ['a2', 'Mia', 'character-female-b'], ['a3', 'Leo', 'character-male-g'], ['a4', 'Ana', 'character-female-a'],
  ['a5', 'Kai', 'character-worker'], ['a6', 'Zoe', 'character-female-c'], ['a7', 'Ben', 'character-male-c'], ['a8', 'Ivy', 'character-female-e'],
  ['a9', 'Max', 'character-alien'], ['a10', 'R0-B0', 'character-robot'],
];
