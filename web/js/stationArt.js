/* Action-driven animated SVG scenes for Passline Live Kitchen Floor.
 * Each scene visualizes the ACTUAL culinary technique happening right now:
 * fire, sear, melt, fry, toss, simmer, steam, oven, stretch, whip, pour, plate, pass.
 */

const ACTION_LABEL = {
  fire: 'Live Charcoal',
  sear: 'Cast-Iron Plancha',
  melt: 'Basting & Melt',
  fry: '190°C Flash Fry',
  toss: 'High-Heat Wok',
  simmer: 'Copper Reduction',
  steam: 'Earthen Dum Steam',
  oven: '420°C Stone Deck',
  stretch: 'Dough Bench',
  whip: 'High-Speed Whip',
  pour: 'Bar Extraction',
  plate: 'Precision Plating',
  pass: 'Heated Pass Lamp',
};

export function actionLabel(action) {
  return ACTION_LABEL[action] || 'Active Prep';
}

export function stationSceneSvg(actionOrSpecialty = '', isActive = false, chefAccent = '#E89A3C') {
  const k = String(actionOrSpecialty || '').toLowerCase();
  let mode = 'idle';
  if (!isActive) {
    mode = 'idle';
  } else if (['fire', 'sear', 'melt', 'fry', 'toss', 'simmer', 'steam', 'oven', 'stretch', 'whip', 'pour', 'plate', 'pass'].includes(k)) {
    mode = k;
  } else if (k.includes('oven')) mode = 'oven';
  else if (k.includes('bar') || k.includes('pastry')) mode = 'whip';
  else if (k.includes('wok') || k.includes('plancha')) mode = 'toss';
  else mode = 'fire';

  const cls = `st-scene st-mode-${mode} ${isActive ? 'is-firing' : 'is-idle'}`;

  // Articulated chef bust with dynamic hat, apron, collar, and working arm
  const chef = `
    <g class="st-chef">
      <ellipse cx="48" cy="81" rx="22" ry="4" fill="rgba(0,0,0,0.35)"/>
      <!-- classic pleated toque -->
      <path d="M40 28c-4.5 0-8-3.4-8-7.6 0-3.2 2.2-6 5.2-6.8C38.5 9.6 42.5 7 47.5 7s9 2.6 10.3 6.6c3 .8 5.2 3.6 5.2 6.8 0 4.2-3.5 7.6-8 7.6H40Z" fill="#F7F2E8"/>
      <path d="M42 15v9M47.5 13v11M53 15v9" stroke="rgba(14,21,48,0.12)" stroke-width="1.2"/>
      <rect x="37" y="27" width="21" height="8" rx="2" fill="#E6DFD2"/>
      <!-- head + subtle hair -->
      <circle cx="47.5" cy="41.5" r="9.8" fill="#C9966E"/>
      <path d="M38 39c2-4.5 16-5 19-1" fill="none" stroke="#2B2118" stroke-width="2.6" stroke-linecap="round"/>
      <!-- torso jacket -->
      <path d="M26 82c1.2-15.5 9-25 21.5-25S68 66.5 69 82H26Z" fill="#1A1F2B" stroke="${chefAccent}" stroke-opacity="0.45" stroke-width="1.3"/>
      <path d="M43 57h9l-2 17h-5l-2-17Z" fill="#2A3142"/>
      <circle cx="47.5" cy="63" r="1.3" fill="${chefAccent}"/>
      <circle cx="47.5" cy="69" r="1.3" fill="${chefAccent}"/>
      <!-- apron waist -->
      <path d="M33 73h29v9H33z" fill="#0F131A" opacity="0.65"/>
      <!-- articulated foreground arm -->
      <g class="st-arm-rig">
        <path d="M58 63c9 1 16-2 23-8" fill="none" stroke="#1A1F2B" stroke-width="8.5" stroke-linecap="round"/>
        <path d="M58 63c9 1 16-2 23-8" fill="none" stroke="${chefAccent}" stroke-opacity="0.28" stroke-width="8.5" stroke-linecap="round" stroke-dasharray="1 24"/>
        <circle cx="82" cy="54.5" r="4" fill="#C9966E"/>
      </g>
    </g>
  `;

  // Ambient kitchen pass counter + hanging warm pass lamps
  const bgFrame = `
    <g opacity="0.85">
      <line x1="88" y1="0" x2="88" y2="12" stroke="rgba(247,242,232,0.16)" stroke-width="1.4"/>
      <path d="M79 12h18l-2 5H81l-2-5Z" fill="#232833"/>
      <line x1="168" y1="0" x2="168" y2="12" stroke="rgba(247,242,232,0.16)" stroke-width="1.4"/>
      <path d="M159 12h18l-2 5h-14l-2-5Z" fill="#232833"/>
      <ellipse cx="128" cy="82" rx="84" ry="4" fill="rgba(0,0,0,0.4)"/>
    </g>
  `;

  const counter = `<rect x="8" y="81" width="204" height="5" rx="2.5" fill="#262C38"/><line x1="10" y1="81" x2="210" y2="81" stroke="rgba(247,242,232,0.22)" stroke-width="1.2"/>`;

  const steamCurls = (cx = 136, color = '#F7F2E8') => `
    <g class="st-steam">
      <path class="st-wisp st-wisp-1" d="M${cx - 12} 49c-3-6 4-11 0-17s3-9 1-13" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round"/>
      <path class="st-wisp st-wisp-2" d="M${cx + 4} 47c3-6-4-12 1-18s-2-9 0-12" fill="none" stroke="#FFB85C" stroke-width="1.8" stroke-linecap="round"/>
      <path class="st-wisp st-wisp-3" d="M${cx + 20} 50c-2-5 3-10 0-15" fill="none" stroke="${color}" stroke-width="1.6" stroke-linecap="round"/>
    </g>
  `;

  let prop = '';
  let glowColor = '#E89A3C';

  if (mode === 'idle') {
    glowColor = '#38B27A';
    prop = `
      <!-- Clean, empty workstation ready for incoming orders -->
      <rect x="102" y="75" width="76" height="6" rx="2" fill="#1C212D" stroke="rgba(56,178,122,0.28)" stroke-width="1"/>
      <circle cx="140" cy="60" r="14" fill="rgba(56,178,122,0.08)" stroke="rgba(56,178,122,0.32)" stroke-width="1.2" stroke-dasharray="3 3"/>
      <path d="M134 60l4 4 8-8" fill="none" stroke="#38B27A" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" opacity="0.8"/>
    `;
  } else if (mode === 'fire') {
    glowColor = '#E6574C';
    prop = `
      <rect x="96" y="59" width="84" height="22" rx="4" fill="#202530" stroke="rgba(247,242,232,0.16)" stroke-width="1.3"/>
      <rect x="102" y="64" width="72" height="12" rx="2" fill="#12141A"/>
      <g class="st-flames">
        <path d="M108 64c3-14 8-18 12-26 4 10 8 12 11 26h-23Z" fill="#E6574C"/>
        <path d="M126 64c3-16 9-21 13-30 5 11 9 15 11 30h-24Z" fill="#E89A3C"/>
        <path d="M146 64c2-12 7-15 10-22 3 8 6 10 8 22h-18Z" fill="#E6574C"/>
        <path d="M133 64c1-9 4-13 7-18 3 6 5 9 6 18h-13Z" fill="#FFD43B"/>
      </g>
      <g class="st-skewer">
        <line x1="82" y1="48" x2="184" y2="48" stroke="#E5E7EB" stroke-width="2.2" stroke-linecap="round"/>
        <rect x="112" y="42" width="11" height="12" rx="3" fill="#C9642A"/>
        <rect x="128" y="42" width="11" height="12" rx="3" fill="#A63F1E"/>
        <rect x="144" y="42" width="11" height="12" rx="3" fill="#D4742E"/>
        <rect x="160" y="42" width="9" height="12" rx="3" fill="#9E3A1C"/>
      </g>
      <circle class="st-spark st-s1" cx="122" cy="36" r="1.6" fill="#FFD43B"/>
      <circle class="st-spark st-s2" cx="152" cy="32" r="1.4" fill="#FFB85C"/>
      ${steamCurls(138)}
    `;
  } else if (mode === 'sear' || mode === 'melt') {
    glowColor = mode === 'melt' ? '#FFD43B' : '#E89A3C';
    prop = `
      <!-- flat-top plancha -->
      <rect x="96" y="62" width="88" height="19" rx="3" fill="#232833" stroke="rgba(247,242,232,0.18)" stroke-width="1.3"/>
      <rect x="94" y="59" width="92" height="5" rx="2" fill="#3D4556"/>
      <!-- patty / grilled sourdough -->
      <rect x="114" y="48" width="44" height="11" rx="4" fill="#7D451F"/>
      ${mode === 'melt'
        ? `<path class="st-cheese" d="M114 48h44l-3 7c-3 5-7 0-10 4-3 3-6-3-9 2-3-5-6 0-10-4-4-2-7 3-12-9Z" fill="#FFD43B"/>
           <rect x="112" y="41" width="48" height="8" rx="3.5" fill="#C98842"/>`
        : `<ellipse cx="136" cy="59" rx="28" ry="3" fill="#FFB85C" opacity="0.35"/>`
      }
      <!-- metal press / spatula -->
      <g class="st-press">
        <rect x="121" y="34" width="30" height="5" rx="1.5" fill="#D1D5DB"/>
        <line x1="82" y1="53" x2="122" y2="36" stroke="#9CA3AF" stroke-width="3" stroke-linecap="round"/>
      </g>
      <!-- sizzle pops -->
      <circle class="st-bubble st-b1" cx="108" cy="57" r="2" fill="#FFB85C"/>
      <circle class="st-bubble st-b2" cx="164" cy="56" r="2.2" fill="#FFD43B"/>
      <circle class="st-bubble st-b3" cx="120" cy="58" r="1.5" fill="#F7F2E8"/>
      ${steamCurls(136)}
    `;
  } else if (mode === 'fry') {
    glowColor = '#FFB85C';
    prop = `
      <!-- deep fryer tank -->
      <rect x="102" y="48" width="76" height="33" rx="5" fill="#232833" stroke="rgba(247,242,232,0.18)" stroke-width="1.3"/>
      <rect x="108" y="53" width="64" height="22" rx="3" fill="#B57414" fill-opacity="0.72"/>
      <!-- bubbling fry basket -->
      <g class="st-basket">
        <rect x="114" y="44" width="52" height="24" rx="3" fill="none" stroke="#E5E7EB" stroke-width="1.8" stroke-dasharray="3 2"/>
        <line x1="80" y1="52" x2="114" y2="45" stroke="#D1D5DB" stroke-width="3" stroke-linecap="round"/>
        <!-- golden fries -->
        <rect x="120" y="48" width="5" height="16" rx="1.5" fill="#FFD43B" transform="rotate(-12 122 56)"/>
        <rect x="130" y="47" width="5" height="16" rx="1.5" fill="#FFB85C" transform="rotate(8 132 55)"/>
        <rect x="142" y="48" width="5" height="16" rx="1.5" fill="#FFD43B" transform="rotate(-8 144 56)"/>
        <rect x="152" y="49" width="5" height="14" rx="1.5" fill="#E89A3C" transform="rotate(14 154 56)"/>
      </g>
      <circle class="st-bubble st-b1" cx="122" cy="54" r="2.2" fill="#FFF3BF"/>
      <circle class="st-bubble st-b2" cx="144" cy="53" r="2.6" fill="#FFF3BF"/>
      <circle class="st-bubble st-b3" cx="158" cy="55" r="1.8" fill="#FFD43B"/>
      ${steamCurls(140)}
    `;
  } else if (mode === 'toss') {
    glowColor = '#E89A3C';
    prop = `
      <g class="st-flames">
        <path d="M108 80c3-10 8-14 12-20 4 7 9 4 13 11 2-5 5-6 8-12 3 7 8 10 9 21h-42Z" fill="#E89A3C"/>
        <path d="M118 80c2-6 5-10 9-14 3 5 7 8 9 14h-18Z" fill="#FFD43B"/>
      </g>
      <g class="st-wok">
        <path d="M100 54h66c-2 14-14 21-33 21s-31-7-33-21Z" fill="#1C212D" stroke="rgba(247,242,232,0.34)" stroke-width="1.6"/>
        <line x1="80" y1="54" x2="102" y2="56" stroke="#C9966E" stroke-width="4.2" stroke-linecap="round"/>
        <rect class="st-toss st-toss-1" x="116" y="34" width="7" height="7" rx="1.6" fill="#FFB85C"/>
        <circle class="st-toss st-toss-2" cx="135" cy="27" r="3.6" fill="#38B27A"/>
        <rect class="st-toss st-toss-3" x="148" y="36" width="6.5" height="6.5" rx="1.6" fill="#E6574C"/>
        <circle class="st-toss st-toss-1" cx="127" cy="40" r="2.8" fill="#FFD43B"/>
      </g>
      ${steamCurls(134)}
    `;
  } else if (mode === 'simmer' || mode === 'steam') {
    glowColor = '#E89A3C';
    prop = mode === 'steam' ? `
      <!-- clay dum handi pot -->
      <path d="M106 58c0-10 10-14 30-14s30 4 30 14c0 16-10 23-30 23s-30-7-30-23Z" fill="#6E3B25" stroke="#C98842" stroke-opacity="0.4" stroke-width="1.4"/>
      <ellipse cx="136" cy="45" rx="28" ry="6" fill="#4A2516"/>
      <path class="st-lid" d="M110 44c4-7 48-7 52 0" fill="#8C4E32" stroke="#D4A373" stroke-width="1.5"/>
      <circle cx="136" cy="37" r="3.5" fill="#E89A3C"/>
      ${steamCurls(136, '#FFD43B')}
    ` : `
      <!-- copper reduction saucepan + wooden spoon -->
      <rect x="108" y="48" width="56" height="30" rx="6" fill="#B86B2B" stroke="#FFD43B" stroke-opacity="0.35" stroke-width="1.2"/>
      <ellipse cx="136" cy="48" rx="28" ry="6" fill="#E05F24"/>
      <g class="st-stir">
        <line x1="84" y1="54" x2="140" y2="36" stroke="#D4A373" stroke-width="3.5" stroke-linecap="round"/>
      </g>
      <circle class="st-bubble st-b1" cx="124" cy="47" r="2.2" fill="#FFB85C"/>
      <circle class="st-bubble st-b2" cx="146" cy="46" r="2.4" fill="#FFD43B"/>
      ${steamCurls(136)}
    `;
  } else if (mode === 'oven' || mode === 'stretch') {
    glowColor = '#FFB85C';
    prop = `
      <path d="M98 81V50c0-20 17-34 38-34s38 14 38 34v31H98Z" fill="#242934" stroke="rgba(247,242,232,0.16)" stroke-width="1.5"/>
      <path d="M111 81V56c0-13 11-22 25-22s25 9 25 22v25h-50Z" fill="#101218"/>
      <g class="st-flames">
        <path d="M118 79c2-12 9-16 14-25 4 9 10 13 12 25h-26Z" fill="#E89A3C"/>
        <path d="M126 79c1-7 5-10 8-15 3 5 5 8 7 15h-15Z" fill="#FFD43B"/>
      </g>
      <g class="st-peel">
        <line x1="80" y1="68" x2="138" y2="68" stroke="#C9966E" stroke-width="3.2" stroke-linecap="round"/>
        <ellipse cx="138" cy="66" rx="16" ry="3.5" fill="#E8C391"/>
      </g>
      ${steamCurls(136)}
    `;
  } else if (mode === 'whip' || mode === 'pour') {
    glowColor = '#A78BFA';
    prop = `
      <rect x="116" y="34" width="52" height="47" rx="6" fill="#222733" stroke="rgba(247,242,232,0.16)" stroke-width="1.4"/>
      <rect x="124" y="42" width="16" height="6" rx="2" fill="#A78BFA" fill-opacity="0.75"/>
      <rect x="145" y="42" width="16" height="6" rx="2" fill="#E89A3C" fill-opacity="0.75"/>
      <!-- tall drink glass -->
      <path d="M104 81l2.5-24h18l2.5 24h-23Z" fill="rgba(232,154,60,0.88)" stroke="#F7F2E8" stroke-opacity="0.45" stroke-width="1.2"/>
      <path class="st-foam" d="M106 57h19v5h-19z" fill="#F7F2E8"/>
      <!-- whipping spindle / pour stream -->
      <g class="st-whip-rod">
        <line x1="115.5" y1="22" x2="115.5" y2="62" stroke="#E5E7EB" stroke-width="2"/>
        <ellipse cx="115.5" cy="59" rx="7" ry="2.2" fill="none" stroke="#F7F2E8" stroke-width="1.6"/>
      </g>
      <circle cx="142" cy="70" r="9" fill="#323846" stroke="rgba(247,242,232,0.22)" stroke-width="1.2"/>
      <circle cx="142" cy="70" r="3" fill="#FFD43B"/>
    `;
  } else {
    // plate / pass — spotlight finishing beam + dark slate + garnish tweezers
    glowColor = '#FFD43B';
    prop = `
      <polygon points="104,17 168,17 182,81 90,81" fill="url(#passBeam)" opacity="0.55"/>
      <!-- slate plate & dome dish -->
      <rect x="104" y="72" width="66" height="9" rx="3" fill="#1C212D" stroke="rgba(247,242,232,0.26)" stroke-width="1.2"/>
      <ellipse cx="137" cy="68" rx="22" ry="9" fill="#D4742E"/>
      <ellipse cx="137" cy="65" rx="13" ry="5" fill="#FFD43B" opacity="0.85"/>
      <!-- precision tweezers finishing herb -->
      <g class="st-tweezer">
        <line x1="82" y1="49" x2="132" y2="57" stroke="#E89A3C" stroke-width="2.2" stroke-linecap="round"/>
        <circle cx="135" cy="58" r="3" fill="#38B27A"/>
      </g>
      ${steamCurls(137)}
    `;
  }

  return `
    <svg class="${cls}" viewBox="0 0 220 92" aria-hidden="true">
      <defs>
        <radialGradient id="glow-${mode}" cx="62%" cy="68%" r="48%">
          <stop offset="0%" stop-color="${glowColor}" stop-opacity="${isActive ? 0.42 : 0.12}"/>
          <stop offset="100%" stop-color="#0B0D11" stop-opacity="0"/>
        </radialGradient>
        <linearGradient id="passBeam" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#FFD43B" stop-opacity="0.34"/>
          <stop offset="100%" stop-color="#FFD43B" stop-opacity="0"/>
        </linearGradient>
      </defs>
      ${bgFrame}
      <ellipse cx="136" cy="62" rx="64" ry="34" fill="url(#glow-${mode})"/>
      ${prop}
      ${chef}
      ${counter}
    </svg>
  `;
}

export function capacityRingSvg(load, limit) {
  const pct = Math.max(0, Math.min(100, Math.round((load / Math.max(1, limit)) * 100)));
  const R = 24, C = 2 * Math.PI * R;
  const dash = (pct / 100) * C;
  const color = load > limit ? '#E6574C' : pct >= 60 ? '#E89A3C' : pct > 0 ? '#38B27A' : 'rgba(247,242,232,0.25)';
  return `
    <svg class="st-ring" width="58" height="58" viewBox="0 0 60 60" aria-label="${pct}% station capacity">
      <circle cx="30" cy="30" r="${R}" fill="none" stroke="rgba(255,255,255,0.08)" stroke-width="5"/>
      <circle class="st-ring-arc" cx="30" cy="30" r="${R}" fill="none" stroke="${color}" stroke-width="5"
        stroke-linecap="round" stroke-dasharray="${dash.toFixed(1)} ${C.toFixed(1)}" transform="rotate(-90 30 30)"/>
      <text x="30" y="34" text-anchor="middle" fill="#F7F2E8" font-family="Bricolage Grotesque" font-weight="800" font-size="13">${pct}%</text>
    </svg>
  `;
}
