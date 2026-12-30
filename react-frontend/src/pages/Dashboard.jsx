import { useState } from "react";

import Header from "../components/Header";
import FeatureCard from "../components/FeatureCard";


const features = [

    {
        id: 1,
        title: "Skill Gap Analyzer",
        description: "Identify the skills you need to learn.",
        path: "/skill-analyzer"
    },

    {
        id: 2,
        title: "Resume Analyzer",
        description: "Check resume keywords against a target role.",
        path: "/resume"
    },

    {
        id: 3,
        title: "Learning Roadmap",
        description: "Build your personalized career roadmap.",
        path: "/roadmap"
    },

    {
        id: 4,
        title: "Mock Interview",
        description: "Practice technical and HR interviews.",
        path: "/interview"
    },

    {
        id: 5,
        title: "Coding Practice",
        description: "Improve your problem-solving skills.",
        path: "/coding"
    },

    {
        id: 6,
        title: "Placement Board",
        description: "Discover relevant career opportunities.",
        path: "/jobs"
    },

    {
        id: 7,
        title: "Progress Tracker",
        description: "View your saved skill assessment reports.",
        path: "/progress"
    }

];


function Dashboard({ user }) {

    const [search, setSearch] = useState("");


    const filteredFeatures = features.filter(feature =>
        feature.title.toLowerCase().includes(search.toLowerCase())
    );


    return (

        <section className="dashboard">

            <Header
                title={user.role === "admin" ? "Admin Dashboard" : "Student Dashboard"}
                description={`Welcome, ${user.name}!`}
            />


            <h2>Placement Preparation</h2>


            <input
                className="search-box"
                type="text"
                aria-label="Search features"
                placeholder="Search features..."
                value={search}
                onChange={event => setSearch(event.target.value)}
            />


            <div className="cards">

                {filteredFeatures.map(feature => (

                    <FeatureCard
                        key={feature.id}
                        title={feature.title}
                        description={feature.description}
                        path={feature.path}
                        status={feature.status}
                    />

                ))}

            </div>


            {filteredFeatures.length === 0 && (
                <p>No matching features found.</p>
            )}

        </section>

    );

}

export default Dashboard;