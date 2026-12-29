#include "layout.h"
typedef char check_size[sizeof(struct s) == 16 ? 1 : -1];
typedef char check_nested[sizeof(struct nested) == 32 ? 1 : -1];
typedef char check_bits[sizeof(struct bits) == 4 ? 1 : -1];
struct bits mask = {7, 3};
