import { useState, useEffect } from "react";

import { getReports } from "../services/api";


function Progress({ token }) {

    const [reports, setReports] = useState([]);

    const [loading, setLoading] = useState(true);

    const [error, setError] = useState("");


    useEffect(() => {

        const controller = new AbortController();


        async function loadReports() {

            try {

                const data = await getReports(
                    controller.signal,
                    token
                );
                setReports(data.reports);

            } catch (error) {

                if (!controller.signal.aborted) {
                    setError(error.message);
                }

            } finally {

                if (!controller.signal.aborted) {
                    setLoading(false);
                }

            }

        }


        loadReports();

        return () => controller.abort();

    }, [token]);


    // Calculate dashboard statistics

    const total = reports.length;


    const average = total > 0

        ? reports.reduce(
            (sum, report) => sum + report.percentage, 0
        ) / total

        : 0;


    const highest = total > 0

        ? Math.max(
            ...reports.map(report => report.percentage)
        )

        : 0;


    if (loading) {
        return <p>Loading progress reports...</p>;
    }


    if (error) {
        return <div className="error-message">{error}</div>;
    }


    return (

        <section className="progress-page">

            <h1>Progress Dashboard</h1>

            <p className="progress-subtitle">
                Overview of the latest 50 skill assessments.
            </p>


            <div className="stats-grid">

                <div className="stat-card">

                    <h3>Recent Assessments</h3>

                    <p>{total}</p>

                </div>


                <div className="stat-card">

                    <h3>Average Skill Match</h3>

                    <p>{average.toFixed(1)}%</p>

                </div>


                <div className="stat-card">

                    <h3>Highest Skill Match</h3>

                    <p>{highest.toFixed(1)}%</p>

                </div>

            </div>


            <div className="history-card">

                <h2>Assessment History</h2>


                {reports.length === 0 ? (

                    <p>No assessment reports found.</p>

                ) : (

                    <div className="table-wrapper">

                        <table className="reports-table">

                            <thead>

                                <tr>
                                    <th>Report ID</th>
                                    <th>Target Career</th>
                                    <th>Skill Match</th>
                                    <th>Date</th>
                                </tr>

                            </thead>


                            <tbody>

                                {reports.map(report => (

                                    <tr key={report.id}>

                                        <td data-label="Report ID">{report.id}</td>

                                        <td data-label="Target Career">{report.career}</td>

                                        <td data-label="Skill Match">

                                            <strong>
                                                {report.percentage}%
                                            </strong>

                                            <div className="history-progress">

                                                <div
                                                    style={{
                                                        width: `${report.percentage}%`
                                                    }}
                                                />

                                            </div>

                                        </td>

                                        <td data-label="Date">
                                            {report.created_at
                                                ? new Date(
                                                    report.created_at
                                                ).toLocaleDateString("en-IN")
                                                : "Unknown"
                                            }
                                        </td>

                                    </tr>

                                ))}

                            </tbody>

                        </table>

                    </div>

                )}

            </div>

        </section>

    );

}

export default Progress;