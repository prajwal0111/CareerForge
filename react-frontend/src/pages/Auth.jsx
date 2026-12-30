import { useState } from "react";

import {
    Link,
    useNavigate,
    useLocation
} from "react-router";

import {
    registerUser,
    loginUser,
    getCurrentUser
} from "../services/api";


function Auth({ mode, onLogin }) {

    const isRegister = mode === "register";

    const navigate = useNavigate();

    const location = useLocation();


    const [formData, setFormData] = useState({
        name: "",
        email: "",
        password: ""
    });

    const [loading, setLoading] = useState(false);

    const [error, setError] = useState("");


    function handleChange(event) {

        const { name, value } = event.target;

        setFormData(previous => ({
            ...previous,
            [name]: value
        }));

    }


    async function handleSubmit(event) {

        event.preventDefault();

        setError("");

        setLoading(true);


        try {

            if (isRegister) {

                await registerUser({

                    name: formData.name.trim(),

                    email: formData.email.trim(),

                    password: formData.password

                });


                navigate("/login", {

                    replace: true,

                    state: {
                        registered: true
                    }

                });

            } else {

                const result = await loginUser({

                    email: formData.email.trim(),

                    password: formData.password

                });


                const user = await getCurrentUser(
                    result.access_token
                );


                onLogin({
                    token: result.access_token,
                    user: user
                });


                navigate("/", { replace: true });

            }

        } catch (error) {

            setError(error.message);

        } finally {

            setLoading(false);

        }

    }


    return (

        <div className="auth-page">

            <div className="auth-card">

                <h1>CareerForge</h1>

                <h2>
                    {isRegister
                        ? "Create your account"
                        : "Welcome back"}
                </h2>

                <p className="auth-description">

                    {isRegister
                        ? "Start your placement preparation."
                        : "Sign in to your account."}

                </p>


                {!isRegister && location.state?.registered && (

                    <div className="success-message">
                        Registration successful. Please log in.
                    </div>

                )}


                <form onSubmit={handleSubmit}>

                    {isRegister && (

                        <>

                            <label htmlFor="auth-name">
                                Full Name
                            </label>

                            <input
                                id="auth-name"
                                type="text"
                                name="name"
                                value={formData.name}
                                onChange={handleChange}
                                placeholder="Enter your full name"
                                autoComplete="name"
                                required
                            />

                        </>

                    )}


                    <label htmlFor="auth-email">
                        Email Address
                    </label>

                    <input
                        id="auth-email"
                        type="email"
                        name="email"
                        value={formData.email}
                        onChange={handleChange}
                        placeholder="Enter your email"
                        autoComplete="email"
                        required
                    />


                    <label htmlFor="auth-password">
                        Password
                    </label>

                    <input
                        id="auth-password"
                        type="password"
                        name="password"
                        value={formData.password}
                        onChange={handleChange}
                        placeholder="Enter your password"
                        autoComplete={
                            isRegister
                                ? "new-password"
                                : "current-password"
                        }
                        minLength={15}
                        maxLength={128}
                        required
                    />


                    {isRegister && (

                        <p className="input-hint">
                            Use at least 15 characters.
                        </p>

                    )}


                    {error && (

                        <div
                            className="error-message"
                            role="alert"
                        >
                            {error}
                        </div>

                    )}


                    <button type="submit" disabled={loading}>

                        {loading

                            ? "Please wait..."

                            : isRegister

                                ? "Create Account"

                                : "Login"

                        }

                    </button>

                </form>


                <p className="auth-switch">

                    {isRegister ? (

                        <>
                            Already have an account?{" "}
                            <Link to="/login">Login</Link>
                        </>

                    ) : (

                        <>
                            Don't have an account?{" "}
                            <Link to="/register">
                                Register
                            </Link>
                        </>

                    )}

                </p>

            </div>

        </div>

    );

}

export default Auth;