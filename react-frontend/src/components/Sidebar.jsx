import { useState } from "react";
import { NavLink } from "react-router";


function Sidebar({ user, onLogout }) {

    const [open, setOpen] = useState(false);

    return (

        <aside className="sidebar">

            <div className="sidebar-heading">
                <h2>CareerForge</h2>
                <button className="menu-toggle" aria-expanded={open} aria-controls="account-menu"
                    onClick={() => setOpen(!open)}>
                    {open ? "Close" : "Menu"}
                </button>
            </div>
            <div id="account-menu" className={open ? "expanded" : ""}>


            <div className="sidebar-profile">

                <div className="profile-avatar">

                    {user.name.charAt(0).toUpperCase()}

                </div>

                <strong>{user.name}</strong>

                <small>{user.email}</small>

            </div>


            <nav aria-label="Main" onClick={event => {
                if (event.target.closest("a")) setOpen(false);
            }}>

                <NavLink to="/" end>
                    Dashboard
                </NavLink>

                <NavLink to="/skill-analyzer">
                    Skill Gap Analyzer
                </NavLink>

                <NavLink to="/resume">Resume review</NavLink>
                <NavLink to="/roadmap">Learning roadmap</NavLink>
                <NavLink to="/interview">Mock interview</NavLink>
                <NavLink to="/coding">Coding practice</NavLink>
                <NavLink to="/jobs">{user.role === "admin" ? "Manage jobs" : "Placement board"}</NavLink>
                {user.role === "admin" && <NavLink to="/analytics">Student analytics</NavLink>}
                <NavLink to="/progress">
                    Progress Dashboard
                </NavLink>

            </nav>


            <button
                className="logout-button"
                onClick={onLogout}
            >
                Logout
            </button>

            </div>
        </aside>

    );

}

export default Sidebar;