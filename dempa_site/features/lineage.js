function openTimeline() {
  const timeline = document.getElementById(location.hash.slice(1));
  if (timeline?.matches("details.lineage-paper")) {
    timeline.open = true;
    timeline.scrollIntoView({block: "start"});
  }
}

window.addEventListener("hashchange", openTimeline);
openTimeline();
