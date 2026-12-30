import { Link } from "react-router";


function FeatureCard({ title, description, path, status }) {

    return (

        <div className="card">

            <h3>{title}</h3>

            <p>{description}</p>

            {path ? (

                <Link className="feature-button" to={path}>
                    Get Started
                </Link>

            ) : (

                <span className="feature-status">
                    {status}
                </span>

            )}

        </div>

    );

}

export default FeatureCard;