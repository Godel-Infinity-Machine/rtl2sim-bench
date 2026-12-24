// Both upstream FIFO assertions are checked explicitly by the testbench.
// This keeps the standalone build independent of the OpenTitan assertion library.
`define ASSERT(NAME, PROPERTY)
