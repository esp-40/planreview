const menu = document.querySelector("#menu");
const nav = document.querySelector("#navigation");
const header = document.querySelector(".mast");
header.classList.add("enhanced");
menu.hidden = false;

function closeMenu() {
  menu.setAttribute("aria-expanded", "false");
}
menu.addEventListener("click", () => {
  menu.setAttribute("aria-expanded", String(menu.getAttribute("aria-expanded") !== "true"));
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
    closeMenu();
    menu.focus();
  }
});
document.addEventListener("click", event => {
  if (!menu.contains(event.target)) closeMenu();
});
header.addEventListener("focusout", event => {
  if (event.relatedTarget && !header.contains(event.relatedTarget)) closeMenu();
});
matchMedia("(max-width: 880px)").addEventListener("change", closeMenu);

const sections = [...nav.querySelectorAll('a[href^="#"]')].map(link => ({
  link, section: document.querySelector(link.hash)
}));
function markCurrentSection() {
  const current = sections.find(({section}) => {
    const rect = section.getBoundingClientRect();
    return rect.top <= 128 && rect.bottom > 128;
  });
  for (const item of sections) {
    if (item === current) item.link.setAttribute("aria-current", "location");
    else item.link.removeAttribute("aria-current");
  }
}
markCurrentSection();
window.addEventListener("scroll", markCurrentSection, {passive: true});
window.addEventListener("resize", markCurrentSection);

// Without scripts the anchors lead to five visible articles.
const steps = document.querySelector(".steps");
const tabs = [...steps.querySelectorAll("a")];
const panels = tabs.map(tab => document.querySelector(tab.hash));
steps.setAttribute("role", "tablist");

function selectStep(index) {
  tabs.forEach((tab, i) => {
    const selected = i === index;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    panels[i].hidden = !selected;
  });
}

tabs.forEach((tab, i) => {
  const panel = panels[i];
  tab.id = "step-" + panel.id;
  tab.parentElement.setAttribute("role", "presentation");
  tab.setAttribute("role", "tab");
  tab.setAttribute("aria-controls", panel.id);
  panel.setAttribute("role", "tabpanel");
  panel.setAttribute("aria-labelledby", tab.id);
  panel.tabIndex = 0;
  tab.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    selectStep(i);
  });
  tab.addEventListener("keydown", event => {
    const keys = {
      ArrowRight: (i + 1) % tabs.length,
      ArrowLeft: (i + tabs.length - 1) % tabs.length,
      Home: 0, End: tabs.length - 1, " ": i
    };
    if (!Object.hasOwn(keys, event.key)) return;
    event.preventDefault();
    const next = keys[event.key];
    selectStep(next);
    tabs[next].focus();
  });
});
function followStepAnchor() {
  const index = tabs.findIndex(tab => tab.hash === location.hash);
  if (index === -1) return;
  selectStep(index);
  steps.scrollIntoView({block: "start"});
}
selectStep(0);
followStepAnchor();
window.addEventListener("hashchange", followStepAnchor);

const dialog = document.querySelector("#viewer");
const image = dialog.querySelector("img");
const scrollArea = dialog.querySelector(".zoom-area");
if (typeof dialog.showModal === "function") {
  document.querySelectorAll(".shot").forEach(link => {
    link.setAttribute("aria-haspopup", "dialog");
    link.addEventListener("click", event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      image.alt = link.querySelector("img").alt;
      image.src = link.href;
      document.querySelector("#image-name").textContent = link.getAttribute("aria-label").replace("Enlarge ", "").replace(/^./, c => c.toUpperCase());
      dialog.showModal();
      scrollArea.scrollTo(0, 0);
    });
  });
  dialog.querySelector("button").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", event => {
    if (event.target === dialog) dialog.close();
  });
}

// The youtu.be fallback link is the single source for the video ID.
const demoVideoId = document.querySelector("#media-link").pathname.slice(1);
if (/^[a-zA-Z0-9_-]{11}$/.test(demoVideoId)) {
  const player = document.querySelector("#media");
  player.src = "https://www.youtube-nocookie.com/embed/" + demoVideoId;
  player.hidden = false;
}
