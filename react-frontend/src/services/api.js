const API_URL = "http://127.0.0.1:8000";


async function request(path, options = {}) {

    const response = await fetch(

        `${API_URL}${path}`,

        options

    );


    const data = await response.json();


    if (!response.ok) {

        throw new Error(

            typeof data.detail === "string"

                ? data.detail

                : `Request failed: ${response.status}`

        );

    }


    return data;

}


// Protected skill analysis

export async function analyzeSkills(studentData, token) {

    return request("/analyze-skills", {

        method: "POST",

        headers: {

            "Content-Type": "application/json",

            Authorization: `Bearer ${token}`

        },

        body: JSON.stringify(studentData)

    });

}


// Retrieve authenticated user's reports

export async function getReports(signal, token) {

    return request("/reports", {

        signal,

        headers: {

            Authorization: `Bearer ${token}`

        }

    });

}


// Registration

export async function registerUser(userData) {

    return request("/auth/register", {

        method: "POST",

        headers: {
            "Content-Type": "application/json"
        },

        body: JSON.stringify(userData)

    });

}


// Login

export async function loginUser(userData) {

    return request("/auth/login", {

        method: "POST",

        headers: {
            "Content-Type": "application/json"
        },

        body: JSON.stringify(userData)

    });

}


// Authenticated profile

export async function getCurrentUser(token) {

    return request("/auth/me", {

        headers: {

            Authorization: `Bearer ${token}`

        }

    });

}
export function preparation(token, path = "", body) {
    return request("/prep" + path, {
        method: body ? "POST" : "GET",
        headers: {Authorization: "Bearer " + token, "Content-Type": "application/json"},
        body: JSON.stringify(body)
    });
}

export function readDocx(token, file) {
    return request("/prep/resume-docx", {
        method: "POST",
        headers: {
            Authorization: "Bearer " + token,
            "Content-Type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        },
        body: file
    });
}
