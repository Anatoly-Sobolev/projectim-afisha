"use strict";

const grid = document.getElementById("events");
const cards = [...grid.querySelectorAll(".event")];
const buttons = [...document.querySelectorAll(".period-button")];
const search = document.getElementById("search");
const format = document.getElementById("format");
const month = document.getElementById("month");
const previous = document.getElementById("prev-month");
const next = document.getElementById("next-month");
const title = document.getElementById("calendar-title");
const results = document.getElementById("results");
const empty = document.getElementById("empty");
const emptyText = document.getElementById("empty-text");
const reset = document.getElementById("reset-filters");
const monthNav = document.getElementById("month-nav");

const dateFormat = new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Omsk", year: "numeric", month: "2-digit", day: "2-digit" });
const monthFormat = new Intl.DateTimeFormat("ru-RU", { timeZone: "UTC", month: "long", year: "numeric" });
const normalize = (text) => text.toLocaleLowerCase("ru").replaceAll("ё", "е");
const searchIndex = new Map(cards.map((card) => [card, normalize(card.textContent)]));
let view = getView();
let selectedMonth = new URL(location.href).searchParams.get("month") ?? "";

function getView() {
  return new URL(location.href).searchParams.get("view") === "archive" ? "archive" : "upcoming";
}

function cardView(card, today) {
  const { status, end } = card.dataset;
  return status === "held" || status === "cancelled" || end < today ? "archive" : "upcoming";
}

function setAddress() {
  const url = new URL(location.href);
  if (view === "archive") url.searchParams.set("view", "archive");
  else url.searchParams.delete("view");
  if (selectedMonth) url.searchParams.set("month", selectedMonth);
  else url.searchParams.delete("month");
  url.hash = "";
  history.replaceState(null, "", url);
}

function render() {
  const today = dateFormat.format(new Date());
  const byView = cards.filter((card) => cardView(card, today) === view);
  const words = normalize(search.value).trim().split(/\s+/).filter(Boolean);
  const filtered = byView.filter((card) => {
    return (!format.value || card.dataset.format === format.value) &&
      words.every((word) => searchIndex.get(card).includes(word));
  });
  const months = [...new Set(filtered.map((card) => card.dataset.start.slice(0, 7)))].sort();
  if (!months.includes(selectedMonth)) selectedMonth = "";
  month.replaceChildren(new Option("Все месяцы", ""), ...months.map((key) => {
    const label = monthFormat.format(new Date(key + "-01T00:00:00Z")).replace(/\sг\.$/u, "");
    return new Option(label[0].toUpperCase() + label.slice(1), key);
  }));
  month.value = selectedMonth;
  monthNav.hidden = months.length === 0;
  const index = months.indexOf(selectedMonth);
  previous.disabled = !months.length || index === 0;
  next.disabled = !months.length || index === months.length - 1;
  previous.onclick = () => selectMonth(months[index < 0 ? months.length - 1 : index - 1]);
  next.onclick = () => selectMonth(months[index + 1]);

  const shown = filtered.filter((card) => !selectedMonth || card.dataset.start.startsWith(selectedMonth));
  if (view === "archive") shown.reverse();
  const shownCards = new Set(shown);
  for (const card of cards) {
    card.hidden = !shownCards.has(card);
    card.classList.toggle("featured", view === "upcoming" && card === shown[0] && shown.length > 1);
    const state = card.querySelector(".event-state");
    if (card.dataset.status === "scheduled") {
      state.textContent = card.dataset.end < today ? "Дата прошла" : card.dataset.start <= today ? "По программе сейчас" : "Запланировано";
    }
  }
  for (const [position, card] of shown.entries()) {
    grid.append(card);
    card.querySelector("img").loading = position < 2 ? "eager" : "lazy";
  }

  for (const button of buttons) button.setAttribute("aria-pressed", String(button.dataset.view === view));
  title.textContent = selectedMonth ? month.selectedOptions[0].textContent : view === "archive" ? "Архив событий" : "Ближайшие события";
  results.textContent = "Событий в списке: " + shown.length;
  empty.hidden = shown.length > 0;
  reset.hidden = !words.length && !format.value;
  emptyText.textContent = reset.hidden ?
    (view === "archive" ? "В архиве пока нет событий." : "Новых событий пока нет. Прошедшие события доступны в архиве.") :
    "По этому запросу событий нет.";
}

function selectMonth(value) {
  selectedMonth = value;
  render();
  setAddress();
}

function revealLinkedCard() {
  const card = cards.find((entry) => "#" + entry.id === location.hash);
  if (!card) return;
  view = cardView(card, dateFormat.format(new Date()));
  selectedMonth = "";
  search.value = "";
  format.value = "";
  render();
  card.querySelector("details").open = true;
  requestAnimationFrame(() => card.scrollIntoView());
}

for (const button of buttons) {
  button.addEventListener("click", () => {
    view = button.dataset.view;
    selectedMonth = "";
    render();
    setAddress();
  });
}
search.addEventListener("input", render);
format.addEventListener("change", render);
month.addEventListener("change", () => selectMonth(month.value));
reset.addEventListener("click", () => {
  search.value = "";
  format.value = "";
  selectedMonth = "";
  render();
  setAddress();
  search.focus();
});
window.addEventListener("hashchange", revealLinkedCard);
render();
document.getElementById("controls").hidden = false;
revealLinkedCard();
