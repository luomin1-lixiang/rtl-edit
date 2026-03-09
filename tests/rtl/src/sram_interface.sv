// SRAM interface (no reset port)
module sram_interface (
  input logic clk,
  input logic [19:0] sram_addr,
  output logic [63:0] sram_data
);

  logic [63:0] mem [0:1048575];

  always_ff @(posedge clk) begin
    // No reset
    sram_data <= mem[sram_addr];
  end

endmodule
