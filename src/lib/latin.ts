// A name's letters in the Latin alphabet, for the names of folders and files, which the tools and the shells take in plain
// letters only: "Мой пекарь" → "Moy pekar" (Cyrillic as Bulgarian writes it in Latin, Greek), "Zoë" → "Zoe". A letter with no
// plain one of its own (中) goes. What the user typed is what every page shows. The studio's model.py has the same table (LATIN),
// and scripts/workshop-test.ts holds the two together.
export const LATIN: Record<string, string> = Object.fromEntries((
  'а a б b в v г g д d е e ж zh з z и i й y к k л l м m н n о o п p р r с s т t у u ф f х h ц ts ч ch ш sh щ sht ъ a ю yu я ya '
  + 'ё yo ы y э e і i ї yi є ye ґ g ў u ј j љ lj њ nj ћ c ђ dj џ dz ѓ g ќ k ѕ dz '
  + 'α a β v γ g δ d ε e ζ z η i θ th ι i κ k λ l μ m ν n ξ x ο o π p ρ r σ s ς s τ t υ y φ f χ ch ψ ps ω o '
  + 'ß ss ø o ł l đ d æ ae œ oe ı i ð d þ th'
).split(' ').reduce<[string, string][]>((out, x, i, all) => (i % 2 ? out : [...out, [x, all[i + 1]]]), []));

export function latin(s: string): string {
  // the soft sign has no sound of its own but before an o ("Кръстьо": Krastyo)
  return [...s.normalize('NFC').replace(/ь(?=о)/gi, 'й').replace(/ь/gi, '')].map((c) => {
    const bare = c.normalize('NFKD').replace(/\p{M}/gu, '');
    const to = LATIN[c] ?? LATIN[c.toLowerCase()] ?? LATIN[bare] ?? LATIN[bare.toLowerCase()];
    if (to === undefined) return bare;
    return c === c.toLowerCase() ? to : to.charAt(0).toUpperCase() + to.slice(1);
  }).join('');
}
