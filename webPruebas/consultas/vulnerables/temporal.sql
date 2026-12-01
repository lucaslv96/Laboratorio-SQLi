SELECT EXISTS(SELECT 1 FROM usuarios WHERE email = '{{entrada}}') AS existe;
