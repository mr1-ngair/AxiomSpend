import math 


def f(point):
    x, y = point
    return x**2 + 2*y**2 - 2*x - 4*y










def df(f,x):
    h=1e-5
    
    n=len(x)
    gradient=[0]*n
    for i in range(n):
        x_plus=x.copy()
        x_minus=x.copy()
        
        x_plus[i]+=h
        x_minus[i]-=h
        gradient[i]=(f(x_plus)-f(x_minus))/(2*h)
    return gradient




def gradient_descent(f, x0, learning_rate, max_iter, tol):
    x=x0.copy()
    for i in range(max_iter):
        gradient = df(f, x)
        norm = math.sqrt(sum(gi**2 for gi in gradient ) )
        if norm < tol:
            break 
        
        x=[x[j]-learning_rate * gradient[j] for j in range(len(x))]
        
    return x



print (gradient_descent(
    f,
    x0=[0, 0],
    learning_rate=0.1,
    max_iter=50,
    tol=0.01
))