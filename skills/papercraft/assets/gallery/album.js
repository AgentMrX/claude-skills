// Classic script and relative files so the collection opens directly from a local folder.
'use strict';
const motion = [
  ['atlas', 'The Library Below the Tide', 'Nested folds', 10.2, ['Cover', 'Unfold', 'Rise', 'Flight'],
    'Open the atlas along its spine. Let the pages spread into a stage, then lift the whale from the centre fold.'],
  ['star', 'The Dragon Gate', 'Match cut', 4.8, ['Carp', 'Star', 'Eye', 'Dragon'],
    'Follow the star printed in the carp’s eye. Change the silhouette when the ink fills the frame, then pull back to reveal the dragon.'],
  ['viaduct', 'Night Mail to the Moon', 'Moving supports', 4, ['Approach', 'Lift', 'Align', 'Cross'],
    'Fold the two sides of each arch together so the deck stays level. Settle the rails just before the front wheel arrives.'],
  ['tiers', 'The Great Cake Caper', 'Bellows', 8.6, ['Land', 'Lift', 'Stack', 'Fan'],
    'The icing hides four folded sleeves. Each carries the layers above it. Widen the view as the cake rises, then open the fan.'],
  ['peak', 'A Mountain Before Dawn', 'Carried layers', 5.3, ['Reach', 'Lift', 'Balance', 'Flight'],
    'Keep the forest, peak and flowers together as Hanuman lifts the mountain. Let the distant ridges stay still to show how far it travels.'],
  ['watch', 'Through the Watch', 'Camera passage', 5.2, ['Dial', 'Hinge', 'Leap', 'Fall'],
    'Hinge the dial out of the way. Follow Alice through rings of printed gears, keeping the centre clear as the nearest ring passes the lens.'],
].map(([id, title, kind, duration, labels, notes]) =>
  ({ id, title, kind, duration, labels, notes, src: 'motion/' + id + '.webp', clip: 'motion/' + id + '.mp4' }));

const worlds = [
  ['pine-forest', 'Pine Forest', 'Notice how the staggered tree crowns frame a patch of moss. A cluster of red mushrooms leads the eye through layers of green.'],
  ['desert-oasis', 'Desert Oasis', 'The tents, palms and dunes all break the horizon of the next patch of sand. A few cool pools carry the eye between them.'],
  ['snow-hamlet', 'Snow Hamlet', 'A small lit window can carry an entire night scene. Compare the shadows on the daytime snow with the cool blue pool around the cabin.'],
  ['spring-gardens', 'Spring Gardens', 'Layer blossoms over the tree crowns and archways. Leave breaks in the hedge so the path through the garden reads at play distance.'],
  ['autumn-farmland', 'Autumn Farmland', 'Patches of ochre and brick red lead from the little farmhouses to the orchard. Vary the branch shapes between neighbouring trees.'],
].map(([id, title, notes]) => ({ id, title, kind: 'Game capture', notes, src: id + '.jpg',
  labels: id === 'snow-hamlet' ? ['Play view', 'Detail', 'Night'] : ['Play view', 'Detail'] }));

const studies = [
  ['railway-rising', 'A Railway in Motion', 'Watch the right edge of the track. The arch is turning on two parallel creases while its deck travels up to meet the engine.', 'Scene render'],
  ['material-close', 'Edge & Fibre', 'The slotted shrub shows two planes at once. Compare the lit paper edge with the narrow dark line on the shaded side.'],
  ['figure-sheet', 'The Lantern Keeper', 'A front, profile and back keep the cap and coat consistent. Cut the arm separately and put its pivot inside the shoulder.'],
  ['bakery-interior', 'The Bakery', 'Use two standing walls and leave the ceiling open. Fold the display case and oven from boxes and stage the figures between them.'],
  ['canal-town', 'Canal Town', 'Let the printed water do the work of a street. Build walkable bridge decks and cut the railings from thin card.'],
  ['castle-village', 'The Drawbridge', 'A stepped hill lifts the castle above the roofs. Fold hollow walls and give the bridge a load-bearing crease at the gate.'],
  ['city-rain-night', 'Rain at Night', 'Keep the pavement matte. Print broken bands of amber on the street beneath the lamps and give the tram a clear path.'],
  ['crystal-mine', 'The Crystal Mine', 'Stand crossed shapes in the mine floor. Let their colours spill onto the paper in small pools that pick out the curve of the track.'],
  ['fairground-dusk', 'At the Fair', 'The wheel turns in a single plane. Mount each cabin on a separate pin so it can hang upright as the wheel goes round.'],
  ['harbour-dusk', 'The Last Ferry', 'Small lantern pools guide the eye along the quay. A thin slotted hull and a separate mast give each boat a clean silhouette.'],
  ['jungle-ruin', 'The Hidden Stair', 'Stack the temple in cut steps. Reserve one clear run up its face and let broad leaves break the silhouette on either side.'],
  ['night-country', 'After Sundown', 'At this scale a line of warm dots can mark a whole route. Fold the bridge in sections and keep the surrounding hills quiet.'],
  ['paper-ui', 'The Reference Album', 'The page you are using is built from live text, printed rules and cut-paper controls. Inspect the corners, the pressed frame and the page stock.', 'Interface capture'],
  ['reef', 'Underwater Garden', 'Mount the kelp on crossing planes and let the fish travel between them. Print the ridges of sand into the floor.'],
  ['space-station', 'Orbital Station', 'Use folded prisms for round tanks. Repeat the deck markings across the catwalk to make the walkable route clear.'],
  ['volcano-island', 'The Fire Island', 'Layer the mountain from dark to light. Cut the plume into separate curls and repeat the lava colour in the printed water.'],
].map(([id, title, notes, kind = 'Concept art']) => ({ id, title, notes, kind, src: 'range/' + id + '.jpg' }));

const sets = { motion, worlds, studies };
const find = selector => document.querySelector(selector);
const video = find('video'), still = find('#still'), play = find('#play'), index = find('dialog');
let section, item, current;
const url = (entry) => '#' + section + '/' + entry.id;
const label = (i) => String(i + 1).padStart(2, '0');

// A motion strip has four 512 px frames separated by 4 px of unprinted stock.
function picture(el, entry, i) {
  const image = new Image();
  image.alt = '';
  image.src = entry.src.replace('.jpg', ['', '-close', '-night'][i] + '.jpg');
  if (entry.clip) {
    image.style.width = (2060 / 512 * 100) + '%';
    image.style.left = (-i * 516 / 512 * 100) + '%';
  }
  el.replaceChildren(image);
  return image.src;
}

function revealStage() {
  const mount = find('#mount'), bounds = mount.getBoundingClientRect();
  if (bounds.top < 0 || bounds.bottom > innerHeight) mount.scrollIntoView({ block: 'center' });
}

function showFrame(i) {
  video.pause();
  video.hidden = true;
  still.hidden = false;
  updatePlayback();
  find('#open').href = picture(still, item, i);
  const view = item.labels?.[i];
  still.setAttribute('aria-label', item.title + (view ? ', ' + view : ''));
  find('#keys').querySelectorAll('button').forEach((el, j) => el.setAttribute('aria-pressed', String(j === i)));
}

function showPage() {
  const [set, id] = location.hash.slice(1).split('/');
  section = Object.hasOwn(sets, set) ? set : 'motion';
  const items = sets[section];
  current = Math.max(0, items.findIndex(entry => entry.id === id));
  item = items[current];
  if (index.open) index.close();
  document.title = item.title + ' · Papercraft';
  document.body.dataset.set = section;
  document.querySelectorAll('nav a').forEach(link => {
    if (link.dataset.set === section) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  });
  find('#prev').href = url(items[(current + items.length - 1) % items.length]);
  find('#next').href = url(items[(current + 1) % items.length]);
  find('#number').textContent = 'Plate ' + label(current) + ' / ' + label(items.length - 1);
  find('#kind').textContent = item.kind;
  find('h1').textContent = item.title;
  find('#notes').textContent = item.notes;
  const keys = find('#keys');
  keys.replaceChildren();
  for (const [i, name] of (item.labels || []).entries()) {
    const button = document.createElement('button'), photo = document.createElement('span');
    picture(photo, item, i);
    button.append(photo, name);
    button.onclick = () => { showFrame(i); revealStage(); };
    keys.append(button);
  }
  play.hidden = !item.clip;
  find('#length').textContent = item.clip ? item.duration.toFixed(1) + ' s' : '';
  find('#open span').textContent = item.clip ? 'Open strip' : 'Full image';
  video.removeAttribute('src');
  video.load();
  video.setAttribute('aria-label', item.title + ', excerpt with music and paper sounds');
  showFrame(item.clip ? 3 : 0);
  if (location.hash) window.scrollTo(0, 0);
}

play.onclick = async () => {
  if (!item.clip) return;
  if (!video.paused) return video.pause();
  if (!video.hasAttribute('src')) video.src = item.clip;
  if (!still.hidden) video.currentTime = 0;
  try {
    await video.play();
  } catch (error) {
    if (error.name !== 'AbortError') location.href = item.clip;
  }
};
function updatePlayback() {
  const running = !video.paused;
  if (running) {
    still.hidden = true;
    video.hidden = false;
    revealStage();
    find('#keys').querySelectorAll('button').forEach(el => el.setAttribute('aria-pressed', 'false'));
  }
  find('#verb').textContent = running ? 'Pause' : (!video.hidden && !video.ended ? 'Resume' : 'Play clip');
  find('#glyph').setAttribute('d', running ? 'M3 2h5v16H3zM12 2h5v16h-5z' : 'M4 2 18 10 4 18Z');
}
video.onplay = video.onpause = video.onended = updatePlayback;

find('#browse').onclick = () => {
  video.pause();
  find('#index-title').textContent = find('nav [aria-current]').textContent;
  const list = find('#list');
  list.replaceChildren();
  for (const entry of sets[section]) {
    const link = document.createElement('a'), thumb = document.createElement('span');
    picture(thumb, entry, entry.clip ? 3 : 0);
    link.href = url(entry);
    link.append(thumb, entry.title);
    link.onclick = () => index.close();
    if (entry === item) link.setAttribute('aria-current', 'page');
    list.append(link);
  }
  index.showModal();
};
find('#close').onclick = () => index.close();
window.addEventListener('keydown', event => {
  if (index.open || event.target === video || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  if (event.key === 'ArrowRight') find('#next').click();
  if (event.key === 'ArrowLeft') find('#prev').click();
});
window.addEventListener('hashchange', showPage);
showPage();
