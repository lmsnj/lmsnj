// Kartu "Aksi cepat" Beranda klasik (pages/home/cards.js) -> deretan pintasan Beranda Interaktif.
export const cardShortcuts = (cards) =>
  cards.flatMap((card) => card.actions.map((action) => ({ ...action, color: card.color })))
