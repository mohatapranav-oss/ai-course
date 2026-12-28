"use strict";
// Draws the figures Python already worked out. Nothing is calculated here
// beyond where to put the bars.

(() => {
  const data = JSON.parse(byId("chart-data").textContent);
  const canvas = byId("category-chart");
  const colour = (name) =>
    getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  let tapped = null; // on touch screens the first tap only shows the amount

  const chart = new Chart(canvas, {
    type: "bar",
    data: { labels: data.labels, datasets: [{ data: data.cents, borderRadius: 2 }] },
    options: {
      indexAxis: "y", // sideways, so long category names stay readable
      maintainAspectRatio: false,
      animation: false,
      interaction: { mode: "index", axis: "y", intersect: false }, // the whole row responds
      onClick: (event, found) => {
        if (!found.length) return;
        const { index } = found[0];
        const touch = window.matchMedia("(hover: none)").matches;
        if (!touch || index === tapped) window.location.assign(data.links[index]);
        tapped = index;
      },
      onHover: (event, found) => {
        event.native.target.style.cursor = found.length ? "pointer" : "default";
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          displayColors: false,
          callbacks: {
            label: (item) => `${data.amounts[item.dataIndex]} · ${data.shares[item.dataIndex]} of the week`,
          },
        },
      },
      scales: {
        x: { beginAtZero: true, ticks: { display: false } },
        // Each bar's name with its exact amount, both written by Python.
        y: {
          grid: { display: false },
          ticks: { autoSkip: false, callback: (value, index) => [data.labels[index], data.amounts[index]] },
        },
      },
    },
  });

  function paint() {
    Chart.defaults.font.family = '"Plex Sans", "Segoe UI", sans-serif';
    chart.data.datasets[0].backgroundColor = colour("--accent");
    ["x", "y"].forEach((axis) => {
      chart.options.scales[axis].ticks.color = colour("--muted");
      chart.options.scales[axis].grid.color = colour("--border");
    });
    Object.assign(chart.options.plugins.tooltip, {
      backgroundColor: colour("--text"),
      titleColor: colour("--bg"),
      bodyColor: colour("--bg"),
    });
    chart.update();
  }

  paint();
  document.fonts.ready.then(paint);
  new MutationObserver(paint).observe(document.documentElement, { attributeFilter: ["data-theme"] });
})();
