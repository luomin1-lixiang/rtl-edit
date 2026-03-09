// CPU core module
module cpu_core (
  input logic clk,
  input logic rst_n,
  input logic [31:0] instr_addr,
  output logic [7:0] debug_out
);

  logic [2:0] exec_state;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      exec_state <= 3'b000;
      debug_out <= 8'h00;
    end else begin
      exec_state <= exec_state + 1;
      debug_out <= {instr_addr[7:0]};
    end
  end

endmodule
