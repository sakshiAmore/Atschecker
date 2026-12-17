const form = document.querySelector("#analysis-form");
const status = document.querySelector("#status");
const results = document.querySelector("#results");
const submitButton = form.querySelector("button[type='submit']");

const labels = {
  keyword_match: "Keyword match",
  skills_match: "Skills match",
  experience_match: "Experience match",
  format_quality: "Format quality",
};

function renderChips(element, items, missing = false) {
  element.replaceChildren(...items.map((item) => {
    const chip = document.createElement("span");
    chip.className = `chip${missing ? " missing" : ""}`;
    chip.textContent = item.term;
    chip.title = item.locations.join(", ");
    return chip;
  }));
}

function renderInsights(insights) {
  const container = document.querySelector("#improvements");
  if (!insights.length) {
    const card = document.createElement("article");
    card.className = "improvement-card";
    card.innerHTML = "<h3>No major issues detected</h3><p>Your resume passed the available rule-based checks.</p>";
    container.replaceChildren(card);
    return;
  }
  container.replaceChildren(...insights.map((insight) => {
    const card = document.createElement("article");
    card.className = "improvement-card";
    const items = insight.items.map((item) => {
      const chip = document.createElement("span");
      chip.textContent = item;
      return chip;
    });
    const itemContainer = document.createElement("div");
    itemContainer.className = "improvement-items";
    itemContainer.replaceChildren(...items);
    card.innerHTML = `<h3>${insight.title} (${insight.count})</h3><p>${insight.detail}</p>`;
    card.append(itemContainer);
    return card;
  }));
}

function renderBreakdown(breakdown) {
  const container = document.querySelector("#breakdown");
  container.replaceChildren(...Object.entries(breakdown).map(([key, value]) => {
    const wrapper = document.createElement("div");
    wrapper.className = "metric";
    wrapper.innerHTML = `<span>${labels[key]}</span><strong>${value}%</strong><div class="bar"><span style="width:${value}%"></span></div>`;
    return wrapper;
  }));
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  status.textContent = "";
  submitButton.disabled = true;
  submitButton.textContent = "Analyzing...";
  results.hidden = true;

  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      body: new FormData(form),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Analysis failed.");

    document.querySelector("#score").textContent = data.overall_score;
    document.querySelector("#score-ring").style.setProperty("--score-angle", `${data.overall_score * 3.6}deg`);
    document.querySelector("#quality-label").textContent = data.quality.label;
    document.querySelector("#quality-message").textContent = data.quality.message;
    document.querySelectorAll(".quality-scale span").forEach((item) => {
      item.classList.toggle("active", item.textContent === data.quality.label);
    });
    document.querySelector("#analyzed-file").textContent = data.quality.analyzed_file;
    document.querySelector("#tailored-score").textContent = `${data.tailored_score}%`;
    document.querySelector("#strengths").replaceChildren(
      ...data.quality.strengths.map((item) => {
        const li = document.createElement("li");
        li.textContent = item;
        return li;
      }),
    );
    renderBreakdown(data.breakdown);
    renderChips(document.querySelector("#matched"), data.matched_keywords);
    renderChips(document.querySelector("#missing"), data.missing_keywords, true);
    document.querySelector("#recommendations").replaceChildren(
      ...data.recommendations.map((item) => {
        const li = document.createElement("li");
        li.textContent = `${item.category}: ${item.message}`;
        return li;
      }),
    );
    document.querySelector("#draft").textContent = data.tailored_resume;
    renderInsights(data.quality.improvements);
    results.hidden = false;
  } catch (error) {
    status.textContent = error.message;
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "Analyze my resume";
  }
});

document.querySelector("#copy-draft").addEventListener("click", async () => {
  await navigator.clipboard.writeText(document.querySelector("#draft").textContent);
  const button = document.querySelector("#copy-draft");
  button.textContent = "Copied";
  setTimeout(() => { button.textContent = "Copy draft"; }, 1500);
});

document.querySelector("#download-pdf").addEventListener("click", async () => {
  const button = document.querySelector("#download-pdf");
  button.disabled = true;
  button.textContent = "Preparing...";
  status.textContent = "";
  try {
    const response = await fetch("/api/tailored-pdf", {
      method: "POST",
      body: new FormData(form),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "PDF generation failed.");
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${document.querySelector("#resume").files[0].name.replace(/\.[^.]+$/, "")}-tailored.pdf`;
    link.style.display = "none";
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "Download PDF";
  }
});

document.querySelector("#download-latex").addEventListener("click", async () => {
  const button = document.querySelector("#download-latex");
  button.disabled = true;
  button.textContent = "Preparing...";
  status.textContent = "";
  try {
    const response = await fetch("/api/tailored-latex", {
      method: "POST",
      body: new FormData(form),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "LaTeX generation failed.");
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${document.querySelector("#resume").files[0].name.replace(/\.[^.]+$/, "")}-tailored.tex`;
    link.style.display = "none";
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "Download LaTeX";
  }
});

document.querySelector("#analyze-another").addEventListener("click", () => {
  form.reset();
  results.hidden = true;
  status.textContent = "";
  document.querySelector("#job-description").focus();
});

