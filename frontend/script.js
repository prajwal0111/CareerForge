const API_URL = "http://127.0.0.1:8000";

const form = document.getElementById("skillForm");

const button = form.querySelector("button[type='submit']");


form.addEventListener("submit", async function(event) {

    event.preventDefault();

    // Collect student information

    const name = document.getElementById("name").value.trim();

    const college = document.getElementById("college").value.trim();

    const career = document.getElementById("career").value;

    const skillsInput = document.getElementById("skills").value;


    // Convert skills into an array

    const skills = [...new Set(
        skillsInput
            .toLowerCase()
            .split(",")
            .map(skill => skill.trim())
            .filter(skill => skill !== "")
    )];


    // Validate input

    if (!name || !college || !career || skills.length === 0) {
        alert("Please fill in all fields correctly.");
        return;
    }


    // Create request data

    const studentData = {
        name: name,
        college: college,
        career: career,
        skills: skills
    };


    button.disabled = true;

    button.textContent = "Analyzing...";

    document.getElementById("result").hidden = true;


    try {

        // Send data to FastAPI

        const response = await fetch(
            `${API_URL}/analyze-skills`,
            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify(studentData)
            }
        );


        const data = await response.json();


        // Check for errors

        if (!response.ok) {
            throw new Error(
                typeof data.detail === "string"
                    ? data.detail
                    : "Request failed: " + response.status
            );
        }


        // Get report from Python backend

        const report = data.report;


        // Display the report

        document.getElementById("resultName").textContent =
            data.name;

        document.getElementById("resultCollege").textContent =
            data.college;

        document.getElementById("resultCareer").textContent =
            data.career;

        document.getElementById("matching").textContent =
            report.matching.join(", ") || "None";

        document.getElementById("missing").textContent =
            report.missing.join(", ") || "None";

        document.getElementById("extra").textContent =
            report.extra.join(", ") || "None";

        document.getElementById("percentage").textContent =
            report.percentage.toFixed(2) + "%";


        // Update progress bar

        document.getElementById("progressFill").style.width =
            report.percentage + "%";


        // Show results

        document.getElementById("result").hidden = false;


        document.getElementById("result").scrollIntoView({
            behavior: "smooth"
        });


    } catch (error) {

        console.error(error);

        alert("Analysis failed: " + error.message);

    } finally {

        button.disabled = false;

        button.textContent = "Analyze Skills";

    }

});