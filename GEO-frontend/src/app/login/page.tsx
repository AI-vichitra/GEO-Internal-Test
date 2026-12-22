"use client";

import { SignupPage } from "@/components/signup-page";
import { useRouter } from "next/navigation";

export default function Login() {
    const router = useRouter();

    const handleSuccess = (_token: string, _id: string, role?: string) => {
        router.push(role === "admin" ? "/admin" : "/dashboard");
    };

    return (
        <SignupPage onSuccess={handleSuccess} />
    );
}
