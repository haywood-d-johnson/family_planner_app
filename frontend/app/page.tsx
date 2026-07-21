'use client';

import { HealthData } from "@/lib/types";
import { useEffect, useState } from "react";


const StatusPage = () => {
  const [data, setData] = useState<HealthData | null>(null);
  const [error, setError] = useState<string | null>(null);
  
  useEffect(() => {
    fetch("http://localhost:8000/health")
      .then((res) => res.json())
      .then((data: HealthData) => setData(data))
      .catch((error) => setError(error.message))
  }, []);

  return <>Status: {data?.ok ? "Healthy" : "Unhealthy"}</>;
};

export default StatusPage;