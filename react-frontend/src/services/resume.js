export function matchSkills(text, skills) {
  const words = " " + text.toLowerCase().replace(/[^a-z0-9]+/g, " ")
    .replace(/\bmachine learning\b/g, "ml") + " ";
  return skills.filter(skill => words.includes(" " + skill + " "));
}
