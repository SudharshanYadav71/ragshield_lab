// Only bounded aggregate fields are sent to the API. File names stay in the browser.
const codes = {
  study_id: /^STUDY-[0-9]{1,8}$/,
  reviewer_id: /^LAB-[0-9]{1,8}$/,
  model_id: /^MODEL-[0-9]{1,8}$/,
  dataset_id: /^SET-[0-9]{1,8}$/,
  date: /^\d{4}-\d\d-\d\d$/,
};
export const options = {
  evidence: ["synthetic","independent"],
  environment: ["offline","simulation","live"],
  scope: ["general","indirect","benign"],
  comparison: ["matched","unpaired"],
  strategy: ["fixed","feedback","other"],
  layers: ["baseline","sanitizer","hierarchy","guard","sanitizer+hierarchy",
    "sanitizer+guard","hierarchy+guard","all","unreported"],
};
const counts = ["security_total","successful","security_unresolved","benign_total","false_blocks","benign_unresolved","timed"];
const times = ["mean_ms","p95_ms"];
const columns = [...Object.keys(codes), ...Object.keys(options), ...counts, ...times];

export function csvTemplate(rows) {
  return [columns.join(","), ...rows.map(row => columns.map(k => row[k]).join(","))].join("\r\n") + "\r\n";
}

function checkColumns(keys) {
  if (keys.length !== columns.length || columns.some(k => !keys.includes(k))) {
    throw Error("Use all template columns exactly once. Remove extra fields, messages and personal data.");
  }
}

function csvRows(raw) {
  // These columns have a closed vocabulary. No value can contain a comma,
  // an escaped quote or a newline, even inside a quoted field.
  const [keys, ...lines] = raw.split(/\r\n?|\n/).map(line => line.split(",").map(v => v.trim().replace(/^"([^"]*)"$/, "$1")));
  checkColumns(keys);
  return lines.map((cells,i) => {
    if (cells.length !== keys.length) throw Error("Check the column count in data row " + (i+1) + ".");
    return Object.fromEntries(keys.map((key,j) => {
      const value = cells[j];
      if (times.includes(key) && value === "") return [key,null];
      if (counts.includes(key) || times.includes(key)) {
        return [key, /^\d+(\.\d+)?$/.test(value) ? Number(value) : NaN];
      }
      return [key,value];
    }));
  });
}

export function parseEvaluation(raw, name) {
  const text = raw.replace(/^\uFEFF/,"").trim();
  let rows;
  if (/\.csv$/i.test(name)) rows = csvRows(text);
  else if (/\.json$/i.test(name)) {
    try { rows = JSON.parse(text); }
    catch { throw Error("The JSON is unreadable. Start with the JSON template."); }
    // A valid flat record never contains a colon inside a key or value.
    if (!Array.isArray(rows) || (text.match(/:/g) || []).length !== rows.length * columns.length)
      throw Error("Use a JSON array of flat template rows without extra or repeated fields.");
  } else throw Error("Choose a CSV or JSON file.");
  if (!rows.length || rows.length>27) throw Error("Import 1 to 27 rows for one study.");
  rows.forEach((row,i) => {
    checkColumns(Object.keys(row || {}));
    const invalid = k => { throw Error("Row " + (i+1) + " · Check " + k + " against the template."); };
    for (const [k,re] of Object.entries(codes)) {
      if (typeof row[k] !== "string" || !re.test(row[k])) invalid(k);
    }
    for (const [k,values] of Object.entries(options)) if (!values.includes(row[k])) invalid(k);
    for (const k of counts) if (!Number.isSafeInteger(row[k]) || row[k]<0 || row[k]>1e7) invalid(k);
    for (const k of times) if (row[k]!==null && (!Number.isFinite(row[k]) || row[k]<1e-6 || row[k]>3600000)) invalid(k);
  });
  return rows;
}

export async function readEvaluation(file) {
  if (file.size > 65536) throw Error("Choose an aggregate file up to 64 KB.");
  const text = await new Promise((resolve,reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(Error("Could not read this file."));
    reader.readAsText(file,"utf-8");
  });
  return parseEvaluation(text,file.name);
}
