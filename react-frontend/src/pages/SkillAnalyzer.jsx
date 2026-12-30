import { useLocation, Link } from "react-router";
import { useState } from "react";

import { analyzeSkills } from "../services/api";


function SkillAnalyzer({ token, user }) {

    const draft = useLocation().state;
    const [formData, setFormData] = useState({
        name: user.name,
        college: "",
        career: draft?.career || "",
        skills: draft?.skills || ""
    });

    const [result, setResult] = useState(null);

    const [loading, setLoading] = useState(false);

    const [error, setError] = useState("");


    // Handle input changes

    function handleChange(event) {

        const { name, value } = event.target;

        setFormData(previous => ({
            ...previous,
            [name]: value
        }));

    }


    // Handle form submission

    async function handleSubmit(event) {

        event.preventDefault();

        setError("");
        setResult(null);


        const skills = [...new Set(
            formData.skills
                .toLowerCase()
                .split(",")
                .map(skill => skill.trim())
                .filter(skill => skill !== "")
        )];


        if (
            !formData.name.trim() ||
            !formData.college.trim() ||
            !formData.career ||
            skills.length === 0
        ) {
            setError("Please fill in all fields correctly.");
            return;
        }


        const studentData = {
            name: formData.name.trim(),
            college: formData.college.trim(),
            career: formData.career,
            skills: skills
        };


        setLoading(true);


        try {

            const response = await analyzeSkills(
                studentData,
                token
            );

            setResult(response);

        } catch (error) {

            setError(error.message);

        } finally {

            setLoading(false);

        }

    }


    return (

        <section className="analyzer">

            <h2>Skill Gap Analyzer</h2>

            <p>Compare your current skills with your target career.</p>


            <form onSubmit={handleSubmit}>

                <label htmlFor="student-name">Student Name</label>

                <input
                    id="student-name"
                    type="text"
                    name="name"
                    value={formData.name}
                    readOnly
                    
                />


                <label htmlFor="college">College Name</label>

                <input
                    id="college"
                    type="text"
                    name="college"
                    value={formData.college}
                    onChange={handleChange}
                    placeholder="Enter your college"
                    required
                />


                <label htmlFor="career">Target Career</label>

                <select
                    id="career"
                    name="career"
                    value={formData.career}
                    onChange={handleChange}
                    required
                >

                    <option value="">Select your career</option>

                    <option value="AI Engineer">
                        AI Engineer
                    </option>

                    <option value="Data Scientist">
                        Data Scientist
                    </option>

                    <option value="Full Stack Developer">
                        Full Stack Developer
                    </option>

                </select>


                <label htmlFor="skills">Your Skills</label>

                <textarea
                    id="skills"
                    name="skills"
                    value={formData.skills}
                    onChange={handleChange}
                    placeholder="Python, SQL, Git"
                    required
                />

                <p className="input-hint">
                    Separate skills with commas.
                </p>


                <button type="submit" disabled={loading}>

                    {loading ? "Analyzing..." : "Analyze Skills"}

                </button>

            </form>


            {error && (

                <div className="error-message" role="alert">
                    {error}
                </div>

            )}


            {result && (

                <div className="analysis-result" aria-live="polite">

                    <h2>Skill Gap Report</h2>

                    <p>
                        <strong>Name:</strong> {result.name}
                    </p>

                    <p>
                        <strong>College:</strong> {result.college}
                    </p>

                    <p>
                        <Link to="/roadmap">Open learning roadmap →</Link><br/>
                        <strong>Target Career:</strong> {result.career}
                    </p>


                    <p className="score">
                        {result.report.percentage.toFixed(2)}%
                    </p>

                    <p>Skill Match</p>


                    <div className="progress-track">

                        <div
                            className="progress-fill"
                            style={{
                                width: `${result.report.percentage}%`
                            }}
                        />

                    </div>


                    <h3>Matching Skills</h3>

                    <div className="skill-list">

                        {result.report.matching.length > 0
                            ? result.report.matching.map(skill => (
                                <span
                                    key={skill}
                                    className="skill matching"
                                >
                                    {skill}
                                </span>
                            ))
                            : <p>None</p>
                        }

                    </div>


                    <h3>Missing Skills</h3>

                    <div className="skill-list">

                        {result.report.missing.length > 0
                            ? result.report.missing.map(skill => (
                                <span
                                    key={skill}
                                    className="skill missing"
                                >
                                    {skill}
                                </span>
                            ))
                            : <p>None</p>
                        }

                    </div>


                    <h3>Extra Skills</h3>

                    <div className="skill-list">

                        {result.report.extra.length > 0
                            ? result.report.extra.map(skill => (
                                <span
                                    key={skill}
                                    className="skill extra"
                                >
                                    {skill}
                                </span>
                            ))
                            : <p>None</p>
                        }

                    </div>

                </div>

            )}

        </section>

    );

}

export default SkillAnalyzer;