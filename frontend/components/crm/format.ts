const timeZone = "America/Argentina/Buenos_Aires";

const dateTime = new Intl.DateTimeFormat("es-AR", {
  dateStyle: "short", timeStyle: "short", timeZone
});
const day = new Intl.DateTimeFormat("es-AR", {
  weekday: "short", day: "2-digit", month: "2-digit", timeZone
});
const clock = new Intl.DateTimeFormat("es-AR", {
  hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone
});
const calendarDay = new Intl.DateTimeFormat("sv-SE", {
  year: "numeric", month: "2-digit", day: "2-digit", timeZone
});
const money = new Intl.NumberFormat("es-AR", { useGrouping: true, maximumFractionDigits: 2 });

export function formatDateTime(value: string) {
  return dateTime.format(new Date(value));
}

export function formatDay(value: string) {
  const parts = day.formatToParts(new Date(value));
  const part = (type: string) => parts.find(item => item.type === type)?.value ?? "";
  const weekday = part("weekday").replace(/\.$/, "");
  return `${weekday.charAt(0).toUpperCase()}${weekday.slice(1)} ${part("day")}/${part("month")}`;
}

export function formatDayKey(value: string) {
  return calendarDay.format(new Date(value));
}

export function formatTime(value: string) {
  return clock.format(new Date(value));
}

export function formatMoney(amount: number, currency: string) {
  return `${currency} ${money.format(amount)}`;
}

/**
 * Día y hora de los formularios, siempre en hora de Buenos Aires (UTC−3 fijo, sin horario de
 * verano), igual que las tarjetas y la agenda, sin importar la zona del dispositivo.
 */
export function toIsoFromLocal(date: string, time: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !/^\d{2}:\d{2}$/.test(time)) throw new RangeError("Fecha u hora inválida");
  const value = new Date(`${date}T${time}:00-03:00`);
  if (Number.isNaN(value.getTime())) throw new RangeError("Fecha u hora inválida");
  return value.toISOString();
}

export function toLocalDateInputs(value: string) {
  const date = new Date(value);
  return { date: calendarDay.format(date), time: clock.format(date) };
}

/**
 * Monto escrito a la argentina: punto de miles opcional y coma decimal ("120.000", "120000",
 * "1.500,50"). Un punto que no agrupa de a tres ("120.5") es ambiguo y se rechaza.
 */
export function parseAmount(input: string) {
  const value = input.trim().replace(/\s/g, "");
  const match = /^(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?$/.exec(value);
  if (!match) return NaN;
  return Number(`${match[1].replace(/\./g, "")}.${match[2] ?? "0"}`);
}
