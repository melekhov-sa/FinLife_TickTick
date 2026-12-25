/**
 * Вкладки раздела «Деньги» — одни на все его страницы. Раньше список был
 * скопирован в пять страниц, и на «Кошельках» не было «Накоплений».
 */
export const MONEY_TABS = [
  { id: "/money",      label: "Операции" },
  { id: "/wallets",    label: "Кошельки" },
  { id: "/categories", label: "Категории" },
  { id: "/goals",      label: "Цели" },
  { id: "/savings",    label: "Накопления" },
];

/** Какая вкладка активна на этом адресе; по умолчанию — «Операции». */
export function moneyTabFor(pathname: string | null): string {
  if (!pathname) return "/money";
  const tab = MONEY_TABS.find((t) => t.id !== "/money" && pathname.startsWith(t.id));
  return tab ? tab.id : "/money";
}
