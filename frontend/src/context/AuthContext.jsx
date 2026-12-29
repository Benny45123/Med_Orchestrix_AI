import React, { createContext, useContext, useEffect, useState } from 'react';
import { apiRequest, setActiveUsername } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [users, setUsers] = useState([]);
  const [activeUser, setActiveUserState] = useState(null);
  const [sessionEpoch, setSessionEpoch] = useState(0);
  const [apiHealthy, setApiHealthy] = useState(null);

  useEffect(() => {
    let mounted = true;
    async function init() {
      try {
        const demoUsers = await apiRequest('/api/v1/auth/demo-users');
        if (!mounted) return;
        setUsers(demoUsers);
        const preferred =
          demoUsers.find((u) => u.role_name === 'SUPER_ADMIN') || demoUsers[0] || null;
        if (preferred) {
          setActiveUsername(preferred.username);
          setActiveUserState(preferred);
          setSessionEpoch((n) => n + 1);
        }
        setApiHealthy(true);
      } catch {
        if (mounted) setApiHealthy(false);
      }
    }
    init();
    return () => {
      mounted = false;
    };
  }, []);

  function selectUser(username) {
    const found = users.find((u) => u.username === username);
    if (!found) return;
    setActiveUsername(found.username);
    setActiveUserState(found);
    setSessionEpoch((n) => n + 1);
  }

  return (
    <AuthContext.Provider value={{ users, activeUser, selectUser, sessionEpoch, apiHealthy }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
