import Analytics from "./pages/Analytics";
import { useState } from "react";

import {
    Routes,
    Route,
    Navigate
} from "react-router";

import Preparation from "./pages/Preparation";
import Sidebar from "./components/Sidebar";

import Dashboard from "./pages/Dashboard";
import SkillAnalyzer from "./pages/SkillAnalyzer";
import Progress from "./pages/Progress";
import Auth from "./pages/Auth";

import "./App.css";


function App() {

    const [session, setSession] = useState(null);


    function handleLogin(sessionData) {

        setSession(sessionData);

    }


    function handleLogout() {

        setSession(null);

    }


    if (!session) {

        return (

            <Routes>

                <Route

                    path="/login"

                    element={

                        <Auth
                            key="login"
                            mode="login"
                            onLogin={handleLogin}
                        />

                    }

                />


                <Route

                    path="/register"

                    element={

                        <Auth
                            key="register"
                            mode="register"
                            onLogin={handleLogin}
                        />

                    }

                />


                <Route
                    path="*"
                    element={<Navigate to="/login" replace />}
                />

            </Routes>

        );

    }


    return (

        <div className="layout">

            <Sidebar

                user={session.user}

                onLogout={handleLogout}

            />


            <main className="main-content">
                <Routes>
                    {session.user.role === "admin" &&
                        <Route path="/analytics" element={<Analytics token={session.token} />} />}
                    {["resume","roadmap","interview","coding","jobs"].map(page =>
                        <Route key={page} path={"/"+page} element={
                            <Preparation key={page} page={page} {...session} />
                        }/>
                    )}

                    <Route

                        path="/"

                        element={
                            <Dashboard user={session.user} />
                        }

                    />


                    <Route

                        path="/skill-analyzer"

                        element={

                            <SkillAnalyzer

                                token={session.token}

                                user={session.user}

                            />

                        }

                    />


                    <Route

                        path="/progress"

                        element={

                            <><Preparation page="summary" {...session}/><Progress token={session.token} /></>

                        }

                    />


                    <Route

                        path="*"

                        element={<Navigate to="/" replace />}

                    />

                </Routes>

            </main>

        </div>

    );

}

export default App;