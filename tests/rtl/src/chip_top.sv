// Top-level chip module
module chip_top (
  input logic clk,
  input logic rst_n,
  output logic [7:0] debug_out,
  input logic [31:0] instr_addr
);

  // Instantiate CPU core
  cpu_core u_cpu (
    .clk(clk),
    .rst_n(rst_n),
    .instr_addr(instr_addr),
    .debug_out(debug_out)
  );

  // Instantiate DMA engine
  dma_engine u_dma (
    .clk(clk),
    .rst_n(rst_n)
  );

  // Instantiate memory controller
  mem_controller u_mem (
    .clk(clk),
    .rst_n(rst_n)
  );

endmodule
