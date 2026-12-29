struct s { unsigned a; unsigned b; unsigned char c; };
struct nested { struct s inner; unsigned char end; };
struct bits { unsigned a:3; unsigned :2; unsigned b:2; };
