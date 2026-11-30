// Synthesizable, technology-independent RTL for backend flow testing.
// Ordinary logic ports only: no IO cell, standard-cell or memory-macro instances.
`timescale 1ns/1ps
`default_nettype none
module case3_shift (
    input wire clock,
    input wire reset,
    input wire [7:0] data_in,
    output wire [31:0] data_out
);
    reg [31:0] feedback_state;
    wire feedback_bit = feedback_state[31] ^ feedback_state[21]
                      ^ feedback_state[1] ^ feedback_state[0] ^ data_in[0];
    wire [511:0] shift_state;
    always @(posedge clock) begin
        if (reset)
            feedback_state <= 32'h1;
        else
            feedback_state <= {feedback_state[30:0], feedback_bit} ^ {24'b0, data_in};
    end
    genvar stage;
    generate
        for (stage = 0; stage < 16; stage = stage + 1) begin : g_shift
            localparam [31:0] SEED = 32'h01010101 * (stage + 1);
            reg [31:0] value;
            wire [31:0] previous;
            if (stage == 0) begin : g_first
                assign previous = feedback_state;
            end else begin : g_next
                assign previous = shift_state[(stage - 1) * 32 +: 32];
            end
            always @(posedge clock) begin
                if (reset)
                    value <= SEED;
                else if (data_in[7])
                    value <= previous;
            end
            assign shift_state[stage * 32 +: 32] = value;
        end
    endgenerate
    assign data_out = feedback_state
                    ^ shift_state[31:0] ^ shift_state[63:32]
                    ^ shift_state[95:64] ^ shift_state[127:96]
                    ^ shift_state[159:128] ^ shift_state[191:160]
                    ^ shift_state[223:192] ^ shift_state[255:224]
                    ^ shift_state[287:256] ^ shift_state[319:288]
                    ^ shift_state[351:320] ^ shift_state[383:352]
                    ^ shift_state[415:384] ^ shift_state[447:416]
                    ^ shift_state[479:448] ^ shift_state[511:480];
endmodule

`default_nettype wire
