/* Exercise the 0.5.8 unsigned interval fold with both limits inclusive. */
unsigned bounded_length(unsigned n)
{
    if (n < 20u || n > 8192u) return 7u;
    return n + 3u;
}

unsigned outside(unsigned n)
{
    return n < 20u || n > 8192u;
}
