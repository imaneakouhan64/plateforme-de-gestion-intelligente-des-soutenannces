import { Outlet , useNavigate } from 'react-router-dom';
import { useState, useEffect } from 'react';

type JuryGuardProps = {
    children?: React.ReactNode;
};



export default function JuryGuard({ children }: JuryGuardProps) {
    const navigate = useNavigate();
    const [isAuthorized, setIsAuthorized] = useState<boolean>(false);
    const [checking, setChecking] = useState(true);

    useEffect(() => {
        const checkAuth = async () => {
            const token = localStorage.getItem('token');
            const userStr = localStorage.getItem('user');

            if (!token || !userStr) {
                navigate('/login');
                return;
            }

            try {
                const user = JSON.parse(userStr);
                if (!['jury', 'teacher', 'chef', 'chef de filiere'].includes(user.role)) {
                    navigate(user.role === 'admin' ? '/app' : '/login');
                    return;
                }
                setIsAuthorized(true);
            } catch (e) {
                console.error('JuryGuard: Error parsing user', e);
                navigate('/login');
            } finally {
                setChecking(false);
            }
        };
        checkAuth();
    }, [navigate]);

    if (checking) {
        return <div>Vérification des droits...</div>;
    }

    if (!isAuthorized) {
        return null;
    }

    return children ? <>{children}</> : <Outlet />;
}
